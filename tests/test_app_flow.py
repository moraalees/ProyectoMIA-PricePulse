"""End-to-end UI flow with Streamlit's AppTest (no browser, no API key).

The key property: the app cannot reach phase 4 (numbers and drafts) without
the founder ticking the review box and pressing the validate button.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from pricepulse.llm import LLMError

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture(autouse=True)
def _no_server_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)


def _button(at: AppTest, label_part: str):
    for b in at.button:
        if label_part.lower() in b.label.lower():
            return b
    raise AssertionError(f"No button containing '{label_part}': {[b.label for b in at.button]}")


def _start(lang: str = "en") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["lang"] = lang
    at.run()
    assert not at.exception
    at.button(key="cover_fitflow").click().run()  # leave the welcome page with an example
    assert not at.exception
    return at


def test_example_loads_its_database_and_prefills_inputs():
    at = _start("en")
    summary = at.session_state["summary"]
    assert summary is not None and summary.synthetic
    assert summary.active_customers == at.session_state["in_customers"] == 420
    assert [s.name for s in summary.segments] == [s["name"] for s in at.session_state["segs"]]


def test_full_flow_requires_human_validation():
    at = _start("en")
    assert at.session_state["stage"] == 1
    _button(at, "Analyse").click().run()
    assert not at.exception
    assert at.session_state["stage"] == 3
    assert at.session_state["analysis"] is not None
    assert at.session_state["notice"] == "demo_auto_nokey"  # no key: labelled demo, no crash
    assert at.session_state["proposal"].has_data

    # Validate is disabled until the founder reviews.
    validate = _button(at, "Validate")
    assert validate.disabled
    assert at.session_state["results"] is None

    # Founder changes one estimate and ticks the review box.
    hv = at.session_state["hitl_version"]
    at.slider(key=f"exp_0_{hv}").set_value(at.slider(key=f"exp_0_{hv}").value - 2).run()
    at.checkbox(key=f"reviewed_{hv}").check().run()
    validate = _button(at, "Validate")
    assert not validate.disabled
    validate.click().run()
    assert not at.exception
    assert at.session_state["stage"] == 4
    assert at.session_state["decision"].edited_vs_ai is True
    assert at.session_state["results"]["expected"].mrr_after > 0
    assert all("(" not in h.value for h in at.header)  # "4 · Financial impact", no parenthesis

    # Strategist drafts only after validation.
    _button(at, "Draft").click().run()
    assert not at.exception
    assert at.session_state["strategy"] is not None
    steps = [e["step"] for e in at.session_state["trace"].data["events"]]
    assert steps.index("database") < steps.index("analyst") < steps.index("proposal")
    assert steps.index("human_checkpoint") < steps.index("finance") < steps.index("strategist")
    # The trace is kept internally but no longer shown in the UI.
    assert not any("trace" in e.label.lower() for e in at.expander)


def test_untouched_estimates_need_extra_confirmation():
    at = _start("es")
    _button(at, "Analizar").click().run()
    hv = at.session_state["hitl_version"]
    at.checkbox(key=f"reviewed_{hv}").check().run()
    assert _button(at, "Validar").disabled  # still blocked: accepted every proposal blindly
    at.checkbox(key=f"confirm_{hv}").check().run()
    assert not _button(at, "Validar").disabled


def test_proposed_estimates_are_prefilled_and_editable():
    at = _start("en")
    _button(at, "Analyse").click().run()
    hv = at.session_state["hitl_version"]
    proposal = at.session_state["proposal"]
    assert at.session_state[f"objective_{hv}"] == proposal.objective
    assert at.number_input(key=f"acq_expected_{hv}").value == proposal.acquisition_pct["expected"]
    # Changing a proposed value counts as a human edit (no extra confirmation needed).
    at.number_input(key=f"acq_optimistic_{hv}").set_value(3.0).run()
    at.checkbox(key=f"reviewed_{hv}").check().run()
    assert not _button(at, "Validate").disabled
    _button(at, "Validate").click().run()
    assert at.session_state["decision"].acquisition_pct["optimistic"] == 3.0


def test_objections_can_be_discarded_and_added():
    at = _start("en")
    _button(at, "Analyse").click().run()
    hv = at.session_state["hitl_version"]
    first = at.session_state["analysis"].segments[0].objections[0]
    at.checkbox(key=f"obj_0_0_{hv}").uncheck().run()
    at.text_input(key=f"objnew_0_{hv}").input("We already pay for a competitor").run()
    at.checkbox(key=f"reviewed_{hv}").check().run()
    _button(at, "Validate").click().run()
    kept = at.session_state["decision"].segments[0].kept_objections
    assert first not in kept and "We already pay for a competitor" in kept


def test_invalid_shares_are_rejected():
    at = _start("en")
    ev = at.session_state["editor_version"]
    at.number_input(key=f"seg_share_0_{ev}").set_value(10.0).run()
    _button(at, "Analyse").click().run()
    assert at.session_state["stage"] == 1
    assert any("100" in e.value for e in at.error)


def test_segments_can_be_added_and_removed():
    at = _start("en")
    assert len(at.session_state["segs"]) == 3
    _button(at, "Add segment").click().run()
    assert len(at.session_state["segs"]) == 4
    at.button(key=f"rm_seg_3_{at.session_state['editor_version']}").click().run()
    assert len(at.session_state["segs"]) == 3
    assert not at.exception


def test_failing_free_models_fall_back_to_demo(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def boom(self, *a, **k):
        raise LLMError("all failed", attempts=[{"model": "x:free", "error": "429"}])

    monkeypatch.setattr("pricepulse.llm.OpenRouterClient.complete_json", boom)
    at = _start("en")
    _button(at, "Analyse").click().run()
    assert not at.exception
    assert at.session_state["stage"] == 3
    assert at.session_state["notice"] == "demo_auto_failed"
    assert at.session_state["trace"].data["mode"] == "demo"
    assert any("free models did not answer" in i.value for i in at.info)


def test_language_toggle_switches_everything_and_keeps_progress():
    at = _start("es")
    assert _button(at, "Analizar")
    at.button(key="lang_toggle").click().run()
    assert not at.exception
    assert at.session_state["lang"] == "en"
    assert _button(at, "Analyse")  # UI text switched
    assert at.session_state["in_name"] == "FitFlow"
    assert "Booking" in at.session_state["in_value"]  # example reloaded in English
    assert at.session_state["summary"].segments[0].name == "Price-sensitive"

    # Mid-flow: switching keeps the stage and warns that AI content stays in English.
    _button(at, "Analyse").click().run()
    assert at.session_state["stage"] == 3
    at.button(key="lang_toggle").click().run()
    assert not at.exception
    assert at.session_state["lang"] == "fr"
    assert _button(at, "Valider")
    assert at.session_state["stage"] == 3
    assert at.session_state["analysis"] is not None
    assert any("anglais" in i.value for i in at.info)

    at.button(key="lang_toggle").click().run()
    assert not at.exception
    assert at.session_state["lang"] == "es"
    assert at.session_state["stage"] == 3
    assert at.session_state["analysis"] is not None
    assert _button(at, "Validar")
    assert any("inglés" in i.value for i in at.info)


def test_french_example_and_analysis_run_without_errors():
    at = _start("fr")
    assert at.session_state["lang"] == "fr"
    assert at.session_state["in_name"] == "FitFlow"
    assert "Logiciel" in at.session_state["in_value"]
    _button(at, "Lancer").click().run()
    assert not at.exception
    assert at.session_state["stage"] == 3
    assert at.session_state["analysis"] is not None
    hv = at.session_state["hitl_version"]
    at.checkbox(key=f"reviewed_{hv}").check().run()
    at.checkbox(key=f"confirm_{hv}").check().run()
    _button(at, "Valider").click().run()
    assert not at.exception
    assert at.session_state["stage"] == 4
    _button(at, "Rédiger").click().run()
    assert not at.exception
    assert at.session_state["strategy"] is not None
    assert "tarif" in at.session_state["strategy"].email_subject
