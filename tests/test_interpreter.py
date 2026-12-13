"""Data interpreter: the uploaded database fills the phase-1 form as a draft.

Covers the merge rule (the founder's own text is never overwritten), the
rule-based draft, the AI draft with a fake model (founder facts win, the
price comes from a Python option), the fallback when the models fail, and
the upload flow in the real app with AppTest.
"""

import sqlite3
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from pricepulse import agents, autofill, demo, estimates
from pricepulse.llm import CallInfo, LLMError
from pricepulse.schemas import DataInterpretation

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")


@pytest.fixture(autouse=True)
def _no_server_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)


def _db_bytes(key: str = "fitflow", keep_business: bool = True) -> bytes:
    src = sqlite3.connect(ROOT / "data" / f"{key}.db")
    mem = sqlite3.connect(":memory:")
    src.backup(mem)
    if not keep_business:
        mem.execute("DROP TABLE business")
        mem.commit()
    return mem.serialize()


class FakeClient:
    """Stands in for OpenRouterClient: returns a fixed JSON answer."""

    models = ["fake/model:free"]

    def __init__(self, payload: dict):
        self.payload = payload
        self.messages = None

    def complete_json(self, messages, schema):
        self.messages = messages
        return schema.model_validate(self.payload), CallInfo(model="fake/model:free", prompt_tokens=10, completion_tokens=5)


# --------------------------------------------------------------------------- #
# Merge rule
# --------------------------------------------------------------------------- #
def test_merge_never_overwrites_the_founders_own_text():
    current = {"in_name": "My own name", "in_value": "", "in_notes": "auto text", "in_new_price": 35.0}
    auto = {"in_name": "FitFlow", "in_notes": "auto text", "in_new_price": 35.0}
    proposed = {"in_name": "Draft", "in_value": "Draft value", "in_notes": "New notes", "in_new_price": 32.0, "in_change": None}
    updates, filled, kept = autofill.merge_fields(current, auto, proposed)
    assert updates == {"in_value": "Draft value", "in_notes": "New notes", "in_new_price": 32.0}
    assert kept == ["in_name"]
    assert "in_change" not in filled  # None means "no proposal"


def test_merge_segments_keeps_written_descriptions():
    base = [
        {"name": "A", "share_pct": 50.0, "description": ""},
        {"name": "B", "share_pct": 50.0, "description": "Written by the founder"},
    ]
    segs, filled, kept = autofill.merge_segments(base, {}, {"a": "Draft A", "b": "Draft B"})
    assert [s["description"] for s in segs] == ["Draft A", "Written by the founder"]
    assert (filled, kept) == (1, 1)


# --------------------------------------------------------------------------- #
# Rule-based draft (demo mode)
# --------------------------------------------------------------------------- #
def test_demo_draft_describes_every_segment_and_picks_a_python_option():
    summary = demo.example_summary("fitflow", "en")
    draft, event = agents.run_interpreter(summary, "en", None)
    assert [s.segment for s in draft.segments] == [s.name for s in summary.segments]
    assert "16.9%" in draft.segments[0].description  # cites the past reaction
    option = agents.option_for(draft, event["price_options"])
    assert option is not None and option.change_pct > 0
    assert option.expected_retention_pct >= option.breakeven_retention_pct + 2
    assert draft.change_type == "increase"


def test_demo_draft_proposes_no_price_when_every_option_loses():
    summary = demo.example_summary("linguabox", "es")
    draft, event = agents.run_interpreter(summary, "es", None)
    assert draft.chosen_change_pct is None and draft.change_type is None
    assert agents.option_for(draft, event["price_options"]) is None
    assert "elige tú" in draft.price_reason


def test_price_options_are_rounded_and_compared_with_no_change():
    summary = demo.example_summary("datanest", "en")
    options = estimates.price_options(summary)
    assert all(o.new_price == int(o.new_price) for o in options)  # prices from 20 up are whole numbers
    assert [o.change_pct > 0 for o in options] == [False, True, True, True, True]


# --------------------------------------------------------------------------- #
# AI draft with a fake model
# --------------------------------------------------------------------------- #
AI_ANSWER = {
    "service_name": "Guessed name",
    "value_proposition": "Guessed value proposition for gyms.",
    "change_type": "increase",
    "chosen_change_pct": 11,  # snaps to the nearest Python option (+10.3 %)
    "price_reason": "A moderate rise stays above break-even.",
    "change_notes": "Data says the price-sensitive segment reacts strongly.",
    "segments": [
        {"segment": "power users", "description": "Heavy users with annual plans; they barely reacted."},
        {"segment": "Price-sensitive", "description": "Low usage and low NPS; many left after the last rise."},
    ],
    "data_warnings": ["Only one past price change."],
}


def test_ai_draft_uses_founder_facts_and_python_prices():
    summary = demo.example_summary("fitflow", "en")  # includes the business table
    client = FakeClient(AI_ANSWER)
    draft, event = agents.run_interpreter(summary, "en", client)
    assert draft.service_name == "FitFlow"  # the business table wins over the model
    assert draft.value_proposition.startswith("Booking and payments software")
    option = agents.option_for(draft, event["price_options"])
    assert option is not None and option.new_price == 32.0 and option.change_pct == 10.3
    names = [s.segment for s in draft.segments]
    assert names == ["Price-sensitive", "ROI-focused", "Power users"]  # exact names, data order
    assert draft.segments[2].description.startswith("Heavy users")
    assert draft.segments[1].description  # missing from the model: filled by rules
    assert "Only one past price change." in draft.data_warnings
    assert event["engine"] == "openrouter" and event["call"]["total_tokens"] == 15
    prompt = client.messages[1]["content"]
    assert "price_options" in prompt and "customer_id" not in prompt  # metrics only, no rows


def test_ai_draft_rejects_a_price_that_is_not_an_option():
    summary = demo.example_summary("fitflow", "en")
    draft, _ = agents.run_interpreter(summary, "en", FakeClient({**AI_ANSWER, "chosen_change_pct": 42}))
    assert draft.chosen_change_pct is None and draft.change_type is None


def test_interpretation_trims_overlong_text():
    d = DataInterpretation.model_validate(
        {"service_name": "x" * 200, "segments": [{"segment": "a", "description": "y" * 900}]}
    )
    assert len(d.service_name) == 80 and len(d.segments[0].description) == 400


# --------------------------------------------------------------------------- #
# Upload flow in the app
# --------------------------------------------------------------------------- #
def _start(lang: str = "en") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["lang"] = lang
    at.run()
    assert not at.exception
    at.button(key="cover_fitflow").click().run()  # leave the welcome page with an example
    assert not at.exception
    return at


def test_upload_without_business_table_drafts_the_form():
    at = _start("es")
    at.file_uploader[0].set_value(("mis_clientes.db", _db_bytes(keep_business=False), "application/octet-stream")).run()
    assert not at.exception
    ss = at.session_state
    interp = ss["interp"]
    assert interp["engine"] == "demo" and interp["notice"] == "interp_nokey"
    assert ss["in_name"] == "" and ss["in_value"] == ""  # the example's text is not kept
    assert ss["in_use_margin"] is False  # nor its margin
    assert ss["in_notes"].startswith("Según tus datos")
    assert ss["in_new_price"] == 35.0 and ss["in_change"] == "increase"
    assert all(s["description"] for s in ss["segs"])
    assert any("Rellenado" in m.value for m in at.markdown)


def test_upload_with_business_table_fills_name_and_margin():
    at = _start("en")
    at.file_uploader[0].set_value(("fitflow_copy.db", _db_bytes(), "application/octet-stream")).run()
    ss = at.session_state
    assert ss["in_name"] == "FitFlow" and ss["in_use_margin"] and ss["in_margin"] == 78.0


def test_reinterpret_keeps_what_the_founder_wrote():
    at = _start("en")
    at.file_uploader[0].set_value(("clients.db", _db_bytes(keep_business=False), "application/octet-stream")).run()
    at.text_input(key="in_name").input("Studio Planner").run()
    at.text_area(key="in_value").input("Bookings for small studios, written by me.").run()
    next(b for b in at.button if b.label == "Interpret again").click().run()
    assert not at.exception
    assert at.session_state["in_name"] == "Studio Planner"
    assert at.session_state["in_value"] == "Bookings for small studios, written by me."


def test_upload_then_analyse_logs_the_interpreter_in_order():
    at = _start("en")
    at.file_uploader[0].set_value(("clients.db", _db_bytes(), "application/octet-stream")).run()
    next(b for b in at.button if "Analyse" in b.label).click().run()
    assert not at.exception and at.session_state["stage"] == 3
    steps = [e["step"] for e in at.session_state["trace"].data["events"]]
    assert steps[:4] == ["input", "database", "interpreter", "analyst"]


def test_csv_upload_is_interpreted_too():
    csv = (
        "customer_id,segment,plan,monthly_price,signup_date,churn_date,monthly_usage,support_tickets,nps\n"
        + "\n".join(
            f"{i},{'Small' if i % 2 else 'Big'},monthly,19.9,2025-0{1 + i % 8}-10,,{5 + i % 7},0,{6 + i % 4}"
            for i in range(1, 61)
        )
    ).encode()
    at = _start("en")
    at.file_uploader[0].set_value(("clients.csv", csv, "text/csv")).run()
    assert not at.exception
    ss = at.session_state
    assert {s["name"] for s in ss["segs"]} == {"Small", "Big"}
    assert ss["interp"]["option"] is None  # no price history: no price proposed
    assert any("no past price changes" in w for w in ss["interp"]["warnings"])


def test_failing_models_draft_with_rules(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def boom(self, messages, schema):
        raise LLMError("all failed", attempts=[{"model": "x:free", "error": "429"}])

    monkeypatch.setattr("pricepulse.llm.OpenRouterClient.complete_json", boom)
    at = _start("en")
    at.file_uploader[0].set_value(("clients.db", _db_bytes(), "application/octet-stream")).run()
    assert not at.exception
    interp = at.session_state["interp"]
    assert interp["engine"] == "demo" and interp["notice"] == "interp_failed"
    assert interp["event"]["error"] == "all failed"
