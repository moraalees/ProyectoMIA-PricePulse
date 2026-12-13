"""Data-based proposals shown at the human checkpoint. Deterministic, no AI.

From the customer database this module proposes, for the planned change:
- a retention range per segment, anchored on how that segment reacted to
  past price changes and on its normal churn;
- the extra customers the change may win (only for price decreases, from
  how sign-ups moved after past changes);
- the objective that fits the numbers (protect the base or the margin).

They are proposals: the founder sees why each one was made and can change
any of them before validating. Without a database the proposal falls back on
the analyst's ranges and on zero new customers.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from . import finance
from .data import DataSummary, SegmentStats
from .schemas import AnalysisResult, BusinessInput, Confidence, Objective

SCENARIOS = finance.SCENARIOS


class RetentionEstimate(BaseModel):
    low: float
    expected: float
    high: float
    confidence: Confidence
    baseline_churn_pct: float          # would leave anyway in 60 days
    price_churn_pct: float             # extra churn attributed to the price change
    sensitivity: float | None          # extra churn points per +1 % of price (from history)
    based_on_change: str | None        # date of the past change used, if any


class Proposal(BaseModel):
    has_data: bool
    retention: dict[str, RetentionEstimate] = Field(default_factory=dict)
    acquisition_pct: dict[str, float]
    acquisition_basis: Literal["no_data", "increase", "decrease_history", "decrease_no_history"]
    signups_per_month: float | None = None
    signup_elasticity: float | None = None   # % change in sign-ups per +1 % price
    objective: Objective
    objective_reason: Literal["decrease", "pays_off", "close_to_breakeven"]
    blended_retention: float                 # expected, weighted by segment share
    breakeven_target: float                  # revenue or profit break-even used


def _baseline_60d(monthly_churn_pct: float) -> float:
    return (1 - (1 - monthly_churn_pct / 100) ** 2) * 100


def segment_estimate(stats: SegmentStats, price_change_pct: float) -> RetentionEstimate:
    base = _baseline_60d(stats.monthly_churn_pct)
    ups = [r for r in stats.price_reactions if r.price_change_pct > 0 and r.customers_before > 0]
    sensitivity = None
    used = None
    sample = 0
    if ups:
        weight = sum(r.customers_before for r in ups)
        sensitivity = sum(
            max(0.0, r.churn_pct - r.baseline_churn_pct) / r.price_change_pct * r.customers_before for r in ups
        ) / weight
        latest = ups[-1]
        used, sample = latest.change_date, latest.customers_before
        max_hist = max(r.price_change_pct for r in ups)
    if price_change_pct > 0:
        extra = (sensitivity if sensitivity is not None else 0.8) * price_change_pct
    else:
        # A decrease removes part of the price-driven churn; it never adds churn.
        extra = -base * 0.4 if price_change_pct < 0 else 0.0
    churn = min(95.0, max(0.0, base + extra))
    expected = 100 - churn

    if sensitivity is None:
        confidence: Confidence = "low"
    elif sample >= 50:
        confidence = "high"
    else:
        confidence = "medium"
    if sensitivity is not None and price_change_pct > 2 * max_hist and confidence != "low":
        confidence = "medium" if confidence == "high" else "low"  # extrapolating far beyond history

    spread = max(2.0, churn * 0.3) * {"high": 1.0, "medium": 1.4, "low": 2.0}[confidence]
    return RetentionEstimate(
        low=round(max(0.0, expected - spread), 1),
        expected=round(expected, 1),
        high=round(min(100.0, expected + spread * 0.6), 1),
        confidence=confidence,
        baseline_churn_pct=round(base, 1),
        price_churn_pct=round(max(0.0, extra), 1),
        sensitivity=round(sensitivity, 2) if sensitivity is not None else None,
        based_on_change=used,
    )


def _acquisition(data: BusinessInput, summary: DataSummary | None) -> tuple[dict, str, float | None, float | None]:
    zero = {s: 0.0 for s in SCENARIOS}
    if summary is None:
        return zero, "no_data", None, None
    pct = data.price_change_pct
    hist = [c for c in summary.price_changes if c.signups_change_pct is not None and c.price_change_pct != 0]
    elasticity = (
        sum(c.signups_change_pct / c.price_change_pct for c in hist) / len(hist) if hist else None
    )
    if pct >= 0:
        return zero, "increase", summary.signups_per_month, elasticity
    if elasticity is None or elasticity >= 0:
        return zero, "decrease_no_history", summary.signups_per_month, elasticity
    # Extra sign-ups over the 60-day window, as % of today's base.
    extra = summary.signups_per_month * 2 * (elasticity * pct / 100)
    expected = max(0.0, extra / data.active_customers * 100)
    return (
        {"pessimistic": round(expected * 0.5, 1), "expected": round(expected, 1), "optimistic": round(expected * 1.5, 1)},
        "decrease_history",
        summary.signups_per_month,
        round(elasticity, 2),
    )


def propose(data: BusinessInput, analysis: AnalysisResult, summary: DataSummary | None) -> Proposal:
    retention: dict[str, RetentionEstimate] = {}
    if summary is not None:
        for seg in data.segments:
            stats = summary.segment(seg.name)
            if stats is not None:
                retention[seg.name] = segment_estimate(stats, data.price_change_pct)

    ai = {a.segment: (a.retention_low + a.retention_high) / 2 for a in analysis.segments}
    blended = sum(
        s.share_pct / 100 * (retention[s.name].expected if s.name in retention else ai.get(s.name, 90.0))
        for s in data.segments
    )
    acq, basis, signups, elasticity = _acquisition(data, summary)

    be_profit = finance.breakeven_retention_profit(data)
    target = be_profit if be_profit is not None and be_profit != float("inf") else finance.breakeven_retention_revenue(data)
    if data.price_change_pct < 0:
        objective, reason = "minimize_churn", "decrease"
    elif blended >= target + 2:
        objective, reason = "maximize_margin", "pays_off"
    else:
        objective, reason = "minimize_churn", "close_to_breakeven"

    return Proposal(
        has_data=summary is not None,
        retention=retention,
        acquisition_pct=acq,
        acquisition_basis=basis,
        signups_per_month=signups,
        signup_elasticity=round(elasticity, 2) if elasticity is not None else None,
        objective=objective,
        objective_reason=reason,
        blended_retention=round(blended, 1),
        breakeven_target=round(target, 1),
    )


# --------------------------------------------------------------------------- #
# Price options for the data interpreter (phase 1)
# --------------------------------------------------------------------------- #
OPTION_PCTS = (-10.0, 5.0, 10.0, 15.0, 20.0)


class PriceOption(BaseModel):
    """One candidate new price, evaluated with the database. Computed in Python."""

    change_pct: float                 # actual %, after rounding the price
    new_price: float
    expected_retention_pct: float     # weighted by segment share
    breakeven_retention_pct: float    # revenue (or profit, if the margin is known)
    expected_revenue_change_pct: float  # vs keeping today's price, existing customers only
    confidence: Confidence


def nice_price(value: float) -> float:
    """Round a price the way people write it: whole units from 20 up, halves below."""
    return float(round(value)) if value >= 20 else round(value * 2) / 2


def price_options(summary: DataSummary, margin_pct: float | None = None) -> list[PriceOption]:
    current = summary.current_price
    cost = current * (1 - margin_pct / 100) if margin_pct is not None else None
    out: list[PriceOption] = []
    seen: set[float] = set()
    # Retention if the price does not change (normal churn only), to compare like with like.
    weight0 = sum(s.share_pct for s in summary.segments) or 1
    keep = sum(s.share_pct * segment_estimate(s, 0.0).expected for s in summary.segments) / weight0
    for target in OPTION_PCTS:
        new = nice_price(current * (1 + target / 100))
        if new <= 0 or new == current or new in seen:
            continue
        seen.add(new)
        pct = (new - current) / current * 100
        ests = [(s.share_pct, segment_estimate(s, pct)) for s in summary.segments]
        weight = sum(w for w, _ in ests) or 1
        retention = sum(w * e.expected for w, e in ests) / weight
        if cost is not None and new > cost:
            breakeven = (current - cost) / (new - cost) * 100
        else:
            breakeven = current / new * 100
        levels = [e.confidence for _, e in ests]
        conf: Confidence = "low" if "low" in levels else ("medium" if "medium" in levels else "high")
        out.append(PriceOption(
            change_pct=round(pct, 1),
            new_price=new,
            expected_retention_pct=round(retention, 1),
            breakeven_retention_pct=round(breakeven, 1),
            expected_revenue_change_pct=round((retention * new / (keep * current) - 1) * 100, 1),
            confidence=conf,
        ))
    return out


def best_option(options: list[PriceOption], summary: DataSummary) -> PriceOption | None:
    """Rule used by demo mode: the increase that earns most while clearly above break-even.

    Without past price increases there is no evidence of price sensitivity, so
    no price is proposed; and options far beyond the largest past increase
    (more than 1.5 times) are skipped, because that would be extrapolating.
    """
    past = [c.price_change_pct for c in summary.price_changes if c.price_change_pct > 0]
    if not past:
        return None
    limit = max(past) * 1.5
    good = [
        o for o in options
        if 0 < o.change_pct <= limit and o.expected_revenue_change_pct > 1
        and o.expected_retention_pct >= o.breakeven_retention_pct + 2
    ]
    return max(good, key=lambda o: o.expected_revenue_change_pct) if good else None
