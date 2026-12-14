"""Customer database, proposals and PDF: metrics checked against hand-built data."""

import sqlite3

import pytest

from pricepulse import data as dbm
from pricepulse import demo, estimates
from pricepulse.pdf_report import build_pdf
from pricepulse.schemas import HumanDecision, SegmentDecision


def _tiny_db() -> sqlite3.Connection:
    """15 active customers, one past price change (10 -> 12, +20%) on 2026-03-01.

    A: 10 monthly customers since 2025-01-01, 2 left on 2026-03-15 (inside the
       60-day window), plus 1 annual customer -> 9 active.
    B: 5 since 2025-06-01, 1 left on 2025-12-01 (outside the window), plus one
       sign-up on 2026-02-01 and one on 2026-04-01 -> 6 active.
    """
    conn = sqlite3.connect(":memory:")
    conn.executescript(dbm.SCHEMA_SQL)
    conn.execute("INSERT INTO price_changes VALUES ('2026-03-01', 10, 12, 'test')")
    rows, cid = [], 0

    def add(seg, plan, signup, churn=None, price=12.0, nps=None):
        nonlocal cid
        cid += 1
        rows.append((cid, seg, plan, price, signup, churn, 5.0, 1, nps))

    for i in range(10):
        add("A", "monthly", "2025-01-01", "2026-03-15" if i < 2 else None, nps=6)
    add("A", "annual", "2025-01-01", nps=9)
    for i in range(5):
        add("B", "monthly", "2025-06-01", "2025-12-01" if i == 0 else None)
    add("B", "monthly", "2026-02-01")
    add("B", "monthly", "2026-04-01")
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.execute("INSERT INTO payments VALUES (1, '2026-03', 12, 'failed')")
    conn.execute("INSERT INTO payments VALUES (2, '2026-03', 12, 'paid')")
    return conn


def test_summary_matches_hand_computed_values():
    s = dbm.summarize(_tiny_db(), "tiny")
    assert s.as_of == "2026-04-01"
    assert s.active_customers == 15
    assert s.current_price == 12.0 and s.mrr == 180.0
    a, b = s.segment("A"), s.segment("b")  # lookup is case-insensitive
    assert (a.active, b.active) == (9, 6)
    assert (a.share_pct, b.share_pct) == (60.0, 40.0)
    assert a.annual_plan_pct == pytest.approx(100 / 9, abs=0.1)
    assert a.avg_nps == pytest.approx((8 * 6 + 9) / 9, abs=0.1)
    assert a.failed_payment_pct == 50.0
    # 2 of the 11 customers active on the change date left within 60 days.
    assert a.price_reactions[0].churn_pct == pytest.approx(2 / 11 * 100, abs=0.1)
    # B: 1 churn in the last year, outside the window; base (0 + 6) / 2; 334 days counted.
    assert b.monthly_churn_pct == pytest.approx(1 / 3 / (334 / 30.44) * 100, abs=0.01)
    # Sign-ups: 1 in the 60 days before the change, 1 after -> 0 % change.
    assert s.price_changes[0].signups_change_pct == 0.0
    assert s.price_changes[0].price_change_pct == 20.0


def test_csv_import_with_semicolons_and_european_dates():
    raw = (
        "customer_id;segment;plan;monthly_price;signup_date;churn_date;nps\n"
        "1;Pymes;monthly;19,5;01/02/2025;;7\n"
        "2;Pymes;annual;19,5;15/03/2025;;9\n"
        "3;Grandes;monthly;19,5;01/01/2025;10/06/2025;\n"
        "4;Grandes;monthly;19,5;01/01/2025;;8\n"
    ).encode("utf-8")
    s = dbm.summarize(dbm.open_csv(raw), "clientes.csv")
    assert s.active_customers == 3
    assert s.current_price == 19.5
    assert s.segment("Pymes").annual_plan_pct == 50.0


def test_bad_files_are_rejected_with_a_clear_error():
    with pytest.raises(dbm.DataError, match="SQLite"):
        dbm.open_bytes(b"not a database")
    with pytest.raises(dbm.DataError, match="monthly_price"):
        dbm.open_csv(b"segment,signup_date\nA,2025-01-01\n")
    empty = sqlite3.connect(":memory:")
    empty.execute("CREATE TABLE other (x)")
    with pytest.raises(dbm.DataError, match="customers"):
        dbm.open_bytes(empty.serialize())


@pytest.mark.parametrize("key", list(demo.EXAMPLES))
def test_example_databases_match_their_examples(key):
    for lang in ("es", "en"):
        ex = demo.EXAMPLES[key][lang]
        s = demo.example_summary(key, lang)
        assert s.synthetic
        assert s.active_customers == ex["active_customers"]
        assert s.current_price == ex["current_price"]
        assert [(x.name, round(x.share_pct)) for x in s.segments] == [
            (seg["name"], seg["share_pct"]) for seg in ex["segments"]
        ]
        assert s.price_changes  # every example has a past change to learn from


def test_segment_estimate_uses_past_reaction():
    stats = dbm.SegmentStats(
        name="X", active=100, share_pct=100, monthly_churn_pct=2.0, avg_tenure_months=12,
        avg_usage=None, avg_tickets=None, avg_nps=None, annual_plan_pct=0, failed_payment_pct=None,
        signups_per_month=5,
        price_reactions=[dbm.PriceReaction(
            change_date="2026-01-01", price_change_pct=10, customers_before=100,
            churn_pct=13.96, baseline_churn_pct=3.96, signups_change_pct=None,
        )],
    )
    up = estimates.segment_estimate(stats, 20)
    assert up.sensitivity == pytest.approx(1.0)                # 10 extra points for +10 %
    assert up.expected == pytest.approx(100 - 3.96 - 20, abs=0.05)
    assert up.confidence == "high"
    assert up.low < up.expected < up.high
    down = estimates.segment_estimate(stats, -10)
    assert down.expected == pytest.approx(100 - 3.96 * 0.6, abs=0.05)
    far = estimates.segment_estimate(stats, 35)               # > 2x the past change
    assert far.confidence == "medium"


def test_proposal_objective_and_acquisition():
    up = demo.example_input("fitflow", "en")
    s = demo.example_summary("fitflow", "en")
    p = estimates.propose(up, demo.demo_analysis(up, "en", s), s)
    assert p.objective == "maximize_margin" and p.objective_reason == "pays_off"
    assert p.blended_retention > p.breakeven_target
    assert p.acquisition_basis == "increase" and p.acquisition_pct["expected"] == 0

    down = demo.example_input("linguabox", "en")
    s = demo.example_summary("linguabox", "en")
    p = estimates.propose(down, demo.demo_analysis(down, "en", s), s)
    assert p.objective == "minimize_churn" and p.objective_reason == "decrease"
    assert p.acquisition_basis == "decrease_history"
    assert 0 < p.acquisition_pct["pessimistic"] < p.acquisition_pct["expected"] < p.acquisition_pct["optimistic"]

    no_db = estimates.propose(up, demo.demo_analysis(up, "en"), None)
    assert not no_db.has_data and no_db.acquisition_basis == "no_data"


def test_analyst_prompt_includes_database_facts():
    from pricepulse.prompts import analyst_messages

    d = demo.example_input("fitflow", "en")
    msgs = analyst_messages(d, "en", demo.example_summary("fitflow", "en"))
    assert "customer_database" in msgs[1]["content"]
    assert "data_based_retention_estimate" in msgs[1]["content"]
    assert "customer_database" not in analyst_messages(d, "en")[1]["content"]


@pytest.mark.parametrize("lang", ["es", "en", "fr"])
def test_pdf_report_builds(lang):
    d = demo.example_input("datanest", lang)
    s = demo.example_summary("datanest", lang)
    a = demo.demo_analysis(d, lang, s)
    dec = HumanDecision(
        segments=[
            SegmentDecision(segment=x.segment, share_pct=seg.share_pct, pessimistic=x.retention_low,
                            expected=x.retention_low, optimistic=x.retention_high, kept_objections=x.objections)
            for x, seg in zip(a.segments, d.segments, strict=True)
        ],
        objective="maximize_margin",
        founder_notes="Notas → con símbolos € y «comillas».",
    )
    from pricepulse import finance

    results = finance.compute_all(d, dec)
    strategy = demo.demo_strategy(d, dec, lang)
    for summ, strat in ((s, strategy), (None, None)):
        pdf = build_pdf(d, a, dec, results, strat, lang, "demo", "abc123", summ)
        assert pdf.startswith(b"%PDF") and len(pdf) > 3000
