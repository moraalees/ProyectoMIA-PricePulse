"""Deterministic revenue engine. Pure Python, no AI.

All money and customer arithmetic happens here, from the percentages the
founder approved at the human checkpoint. Keeping it out of the LLM removes
arithmetic hallucinations and makes every number reproducible and testable.

Model (monthly, per segment ``s``):
    customers_s   = active_customers * share_s
    retained_s    = customers_s * retention_s
    new_customers = active_customers * acquisition
    new_mrr       = (sum(retained_s) + new_customers) * new_price
    gross_profit  = customers * (price - unit_cost),  unit_cost = current_price * (1 - margin)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .schemas import BusinessInput, HumanDecision

SCENARIOS = ("pessimistic", "expected", "optimistic")


@dataclass(frozen=True)
class SegmentOutcome:
    segment: str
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
    """Monthly cost to serve one customer, derived from today's gross margin."""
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
        outcomes.append(
            SegmentOutcome(
                segment=seg.name,
                customers_before=before,
                customers_retained=retained,
                customers_lost=before - retained,
                retention_pct=retention * 100,
                mrr_before=before * data.current_price,
                mrr_after=retained * data.new_price,
            )
        )

    retained = sum(o.customers_retained for o in outcomes)
    lost = sum(o.customers_lost for o in outcomes)
    acquired = data.active_customers * decision.acquisition_pct.get(scenario, 0.0) / 100
    after = retained + acquired

    mrr_before = data.current_mrr
    mrr_after = after * data.new_price

    cost = unit_cost(data)
    if cost is None:
        gp_before = gp_after = gp_delta = gp_delta_pct = None
    else:
        gp_before = data.active_customers * (data.current_price - cost)
        gp_after = after * (data.new_price - cost)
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
