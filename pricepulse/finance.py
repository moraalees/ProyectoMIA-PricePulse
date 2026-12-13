"""Deterministic revenue engine. Pure Python, no AI.

All money and customer arithmetic happens here, from the percentages the
founder approved at the human checkpoint. Keeping it out of the LLM removes
arithmetic hallucinations and makes every number reproducible and testable.

Model (monthly, per segment ``s``):
    price_s       = average fee of the segment today (or the main current price)
    ratio         = new_price / current_price  (same % change for every segment)
    customers_s   = active_customers * share_s
    retained_s    = customers_s * retention_s
    new_customers = active_customers * acquisition, paying the average fee * ratio
    new_mrr       = sum(retained_s * price_s * ratio) + new_customers * avg_price * ratio
    gross_profit  = revenue - cost,  cost per customer = its fee today * (1 - margin)

With one price for everybody (no per-segment fees) this is exactly
``customers * price``; with fees that vary a lot by plan (a real export) it
keeps today's revenue equal to the database's MRR.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .schemas import BusinessInput, HumanDecision

SCENARIOS = ("pessimistic", "expected", "optimistic")


@dataclass(frozen=True)
class SegmentOutcome:
    segment: str
    price_before: float
    price_after: float
    customers_before: float
    customers_retained: float
    customers_lost: float
    retention_pct: float
    mrr_before: float
    mrr_after: float


@dataclass(frozen=True)
class ScenarioResult:
    scenario: str
    customers_before: int
    customers_retained: float
    customers_lost: float
    customers_acquired: float
    customers_after: float
    blended_retention_pct: float
    mrr_before: float
    mrr_after: float
    mrr_delta: float
    mrr_delta_pct: float
    gross_profit_before: float | None
    gross_profit_after: float | None
    gross_profit_delta: float | None
    gross_profit_delta_pct: float | None
    segments: tuple[SegmentOutcome, ...]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["segments"] = [asdict(s) for s in self.segments]
        return d


def unit_cost(data: BusinessInput) -> float | None:
    """Monthly cost to serve one customer at the main price, from today's gross margin.

    With per-segment fees the cost scales with each fee, so the break-even
    retentions below (which only depend on the % change and the margin) still hold.
    """
    if data.gross_margin_pct is None:
        return None
    return data.current_price * (1 - data.gross_margin_pct / 100)


def breakeven_retention_revenue(data: BusinessInput) -> float:
    """Blended retention (%) at which new MRR equals today's MRR, with no acquisition.

    Above 100% means the change cannot keep revenue flat without new customers
    (typical for a price decrease).
    """
    return data.current_price / data.new_price * 100


def breakeven_retention_profit(data: BusinessInput) -> float | None:
    """Blended retention (%) at which gross profit equals today's, or None.

    Returns ``None`` when there is no margin data, and ``inf`` when the new
    price does not even cover the unit cost.
    """
    cost = unit_cost(data)
    if cost is None:
        return None
    new_unit_profit = data.new_price - cost
    if new_unit_profit <= 0:
        return float("inf")
    return (data.current_price - cost) / new_unit_profit * 100


def _pct(delta: float, base: float) -> float:
    return delta / base * 100 if base else 0.0


def compute_scenario(
    data: BusinessInput, decision: HumanDecision, scenario: str
) -> ScenarioResult:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")

    shares = {s.segment: s for s in decision.segments}
    outcomes: list[SegmentOutcome] = []
    for seg in data.segments:
        approved = shares.get(seg.name)
        if approved is None:
            raise ValueError(f"No approved retention for segment '{seg.name}'.")
        retention = getattr(approved, scenario) / 100
        before = data.active_customers * seg.share_pct / 100
        retained = before * retention
        price = data.segment_price(seg)
        outcomes.append(
            SegmentOutcome(
                segment=seg.name,
                price_before=price,
                price_after=price * data.price_ratio,
                customers_before=before,
                customers_retained=retained,
                customers_lost=before - retained,
                retention_pct=retention * 100,
                mrr_before=before * price,
                mrr_after=retained * price * data.price_ratio,
            )
        )

    retained = sum(o.customers_retained for o in outcomes)
    lost = sum(o.customers_lost for o in outcomes)
    acquired = data.active_customers * decision.acquisition_pct.get(scenario, 0.0) / 100
    after = retained + acquired

    mrr_before = data.current_mrr
    mrr_after = sum(o.mrr_after for o in outcomes) + acquired * data.avg_price * data.price_ratio

    if data.gross_margin_pct is None:
        gp_before = gp_after = gp_delta = gp_delta_pct = None
    else:
        # Cost to serve scales with each customer's fee today: cost = fee * (1 - margin).
        keep = 1 - data.gross_margin_pct / 100
        gp_before = mrr_before * (1 - keep)
        cost_after = (sum(o.customers_retained * o.price_before for o in outcomes) + acquired * data.avg_price) * keep
        gp_after = mrr_after - cost_after
        gp_delta = gp_after - gp_before
        gp_delta_pct = _pct(gp_delta, gp_before)

    return ScenarioResult(
        scenario=scenario,
        customers_before=data.active_customers,
        customers_retained=retained,
        customers_lost=lost,
        customers_acquired=acquired,
        customers_after=after,
        blended_retention_pct=_pct(retained, data.active_customers),
        mrr_before=mrr_before,
        mrr_after=mrr_after,
        mrr_delta=mrr_after - mrr_before,
        mrr_delta_pct=_pct(mrr_after - mrr_before, mrr_before),
        gross_profit_before=gp_before,
        gross_profit_after=gp_after,
        gross_profit_delta=gp_delta,
        gross_profit_delta_pct=gp_delta_pct,
        segments=tuple(outcomes),
    )


def compute_all(data: BusinessInput, decision: HumanDecision) -> dict[str, ScenarioResult]:
    return {name: compute_scenario(data, decision, name) for name in SCENARIOS}


def verdict(data: BusinessInput, decision: HumanDecision, results: dict[str, ScenarioResult]) -> dict:
    """A deterministic summary aligned with the founder's objective.

    It states facts (which scenarios gain or lose on the chosen metric); it does
    not tell the founder what to do.
    """
    use_profit = decision.objective == "maximize_margin" and data.gross_margin_pct is not None
    metric = "gross_profit" if use_profit else "mrr"

    def delta(r: ScenarioResult) -> float:
        return (r.gross_profit_delta or 0.0) if use_profit else r.mrr_delta

    positive = [name for name, r in results.items() if delta(r) > 0]
    lost_expected = results["expected"].customers_lost
    return {
        "metric": metric,
        "objective": decision.objective,
        "scenarios_with_gain": positive,
        "expected_delta": delta(results["expected"]),
        "expected_customers_lost": lost_expected,
        "expected_churn_pct": _pct(lost_expected, data.active_customers),
        "breakeven_retention_revenue_pct": breakeven_retention_revenue(data),
        "breakeven_retention_profit_pct": breakeven_retention_profit(data),
        "margin_objective_without_margin_data": decision.objective == "maximize_margin"
        and data.gross_margin_pct is None,
    }
