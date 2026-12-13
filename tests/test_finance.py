"""Finance engine checks. Expected values were computed by hand (shown in comments)."""

import math

import pytest

from pricepulse import finance
from pricepulse.schemas import BusinessInput, HumanDecision, SegmentDecision


@pytest.fixture
def biz() -> BusinessInput:
    # 400 customers at 30 €/month -> 12,000 € MRR. Margin 80% -> unit cost 6 €.
    return BusinessInput(
        service_name="Test",
        value_proposition="A test service used in unit tests.",
        change_type="increase",
        currency="EUR",
        current_price=30,
        new_price=36,
        active_customers=400,
        gross_margin_pct=80,
        segments=[
            {"name": "A", "share_pct": 50},
            {"name": "B", "share_pct": 50},
        ],
    )


@pytest.fixture
def decision() -> HumanDecision:
    return HumanDecision(
        segments=[
            SegmentDecision(segment="A", share_pct=50, pessimistic=70, expected=80, optimistic=90),
            SegmentDecision(segment="B", share_pct=50, pessimistic=90, expected=95, optimistic=100),
        ],
        objective="maximize_margin",
    )


def test_expected_scenario_by_hand(biz, decision):
    r = finance.compute_scenario(biz, decision, "expected")
    # A: 200 * 0.80 = 160 retained, B: 200 * 0.95 = 190 retained -> 350
    assert r.customers_retained == pytest.approx(350)
    assert r.customers_lost == pytest.approx(50)
    assert r.blended_retention_pct == pytest.approx(87.5)
    # MRR: 12,000 -> 350 * 36 = 12,600 (+600, +5%)
    assert r.mrr_before == pytest.approx(12_000)
    assert r.mrr_after == pytest.approx(12_600)
    assert r.mrr_delta == pytest.approx(600)
    assert r.mrr_delta_pct == pytest.approx(5.0)
    # Gross profit: 400 * (30 - 6) = 9,600 -> 350 * (36 - 6) = 10,500 (+900, +9.375%)
    assert r.gross_profit_before == pytest.approx(9_600)
    assert r.gross_profit_after == pytest.approx(10_500)
    assert r.gross_profit_delta_pct == pytest.approx(9.375)


def test_pessimistic_and_segments(biz, decision):
    r = finance.compute_scenario(biz, decision, "pessimistic")
    # A: 140, B: 180 -> 320 retained; MRR 320 * 36 = 11,520 (-4%)
    assert r.customers_retained == pytest.approx(320)
    assert r.mrr_after == pytest.approx(11_520)
    assert r.mrr_delta_pct == pytest.approx(-4.0)
    seg_a = r.segments[0]
    assert seg_a.customers_before == pytest.approx(200)
    assert seg_a.customers_lost == pytest.approx(60)
    assert seg_a.mrr_after == pytest.approx(140 * 36)


def test_acquisition_adds_customers(biz, decision):
    decision = decision.model_copy(update={"acquisition_pct": {"pessimistic": 0, "expected": 10, "optimistic": 0}})
    r = finance.compute_scenario(biz, decision, "expected")
    # 350 retained + 40 new (10% of 400) = 390 -> 390 * 36 = 14,040
    assert r.customers_acquired == pytest.approx(40)
    assert r.customers_after == pytest.approx(390)
    assert r.mrr_after == pytest.approx(14_040)


def test_breakevens(biz):
    # Revenue: 30 / 36 = 83.33%. Profit: (30-6)/(36-6) = 80%.
    assert finance.breakeven_retention_revenue(biz) == pytest.approx(83.333, rel=1e-3)
    assert finance.breakeven_retention_profit(biz) == pytest.approx(80.0)


def test_breakeven_profit_when_price_below_cost(biz):
    low = biz.model_copy(update={"new_price": 5, "change_type": "decrease"})
    assert math.isinf(finance.breakeven_retention_profit(low))


def test_no_margin_means_no_profit_figures(biz, decision):
    no_margin = biz.model_copy(update={"gross_margin_pct": None})
    r = finance.compute_scenario(no_margin, decision, "expected")
    assert r.gross_profit_after is None
    assert finance.breakeven_retention_profit(no_margin) is None
    v = finance.verdict(no_margin, decision, finance.compute_all(no_margin, decision))
    assert v["metric"] == "mrr"
    assert v["margin_objective_without_margin_data"] is True


def test_verdict_lists_scenarios_with_gain(biz, decision):
    results = finance.compute_all(biz, decision)
    v = finance.verdict(biz, decision, results)
    # Profit: pessimistic 320*30=9,600 (=0, not a gain), expected 10,500, optimistic 380*30=11,400
    assert v["metric"] == "gross_profit"
    assert v["scenarios_with_gain"] == ["expected", "optimistic"]
    assert v["expected_customers_lost"] == pytest.approx(50)


def test_missing_segment_decision_raises(biz):
    bad = HumanDecision(
        segments=[SegmentDecision(segment="A", share_pct=50, pessimistic=70, expected=80, optimistic=90)],
        objective="minimize_churn",
    )
    with pytest.raises(ValueError):
        finance.compute_scenario(biz, bad, "expected")


def test_input_validation():
    with pytest.raises(ValueError, match="100"):
        BusinessInput(
            service_name="X", value_proposition="Long enough text here.", change_type="increase",
            current_price=10, new_price=12, active_customers=10,
            segments=[{"name": "A", "share_pct": 60}, {"name": "B", "share_pct": 30}],
        )
    with pytest.raises(ValueError, match="increase"):
        BusinessInput(
            service_name="X", value_proposition="Long enough text here.", change_type="increase",
            current_price=10, new_price=8, active_customers=10,
            segments=[{"name": "A", "share_pct": 100}],
        )
    with pytest.raises(ValueError):
        SegmentDecision(segment="A", share_pct=100, pessimistic=90, expected=80, optimistic=95)


def test_per_segment_fees_by_hand(decision):
    # Fees vary by segment (a real export): A pays 20 €, B pays 100 €. Main price 30 -> 36 (+20 % for all).
    data = BusinessInput(
        service_name="Test", value_proposition="A test service used in unit tests.", change_type="increase",
        current_price=30, new_price=36, active_customers=400, gross_margin_pct=80,
        segments=[{"name": "A", "share_pct": 50, "avg_price": 20}, {"name": "B", "share_pct": 50, "avg_price": 100}],
    )
    d = decision.model_copy(update={"acquisition_pct": {"expected": 5.0}})
    r = finance.compute_scenario(data, d, "expected")
    # Today: 200 * 20 + 200 * 100 = 24,000 (not 400 * 30)
    assert r.mrr_before == pytest.approx(24_000)
    a, b = r.segments
    assert (a.price_before, a.price_after, b.price_after) == pytest.approx((20, 24, 120))
    # A 160 * 24 = 3,840; B 190 * 120 = 22,800; 20 new customers * average fee 60 * 1.2 = 1,440
    assert r.mrr_after == pytest.approx(28_080)
    # Profit: 24,000 * 0.8 = 19,200 -> 28,080 - (160*20 + 190*100 + 20*60) * 0.2 = 23,400
    assert r.gross_profit_before == pytest.approx(19_200)
    assert r.gross_profit_after == pytest.approx(23_400)
    # The break-even depends only on the % change: 30 / 36
    assert finance.breakeven_retention_revenue(data) == pytest.approx(83.333, rel=1e-3)
