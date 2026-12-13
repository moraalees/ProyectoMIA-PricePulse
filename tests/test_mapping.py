"""Any customer export: profiling without personal data, column mapping, normalisation, welcome page.

The fixture ``clientes_ficticios.csv`` is small and fictional, with the same
columns as a real export the app must handle (Spanish names, status column,
churn reason, fees that vary by plan, names and e-mails).
"""

import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from pricepulse import agents, data as dbm, profiling, prompts, schema_map
from pricepulse.llm import CallInfo, LLMError

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
FIXTURE = ROOT / "tests" / "fixtures" / "clientes_ficticios.csv"


@pytest.fixture(autouse=True)
def _no_server_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)


@pytest.fixture
def tables():
    return profiling.load_tables(FIXTURE.read_bytes(), FIXTURE.name)


def _personal_values(df: pd.DataFrame) -> list[str]:
    return list(df["nombre_completo"].head(50)) + list(df["email"].head(50))


class FakeClient:
    models = ["fake/model:free"]

    def __init__(self, payload: dict):
        self.payload = payload

    def complete_json(self, messages, schema):
        self.messages = messages
        return schema.model_validate(self.payload), CallInfo(model="fake/model:free", prompt_tokens=10, completion_tokens=5)


# --------------------------------------------------------------------------- #
# Profile: structure only, never personal values
# --------------------------------------------------------------------------- #
def test_profile_flags_personal_columns_and_hides_their_values(tables):
    prof = profiling.profile(tables, FIXTURE.name)
    t = prof.tables[0]
    assert {c.name for c in t.columns if c.personal} == {"nombre_completo", "email"}
    assert t.column("fecha_alta").kind == "date" and not t.column("fecha_alta").personal
    assert t.column("cuota_mensual_eur").kind == "number"
    assert t.column("estado").kind == "category"
    assert t.column("codigo_cuenta").kind == "id"
    sent = json.dumps(prof.for_prompt(), ensure_ascii=False)
    sent += json.dumps(prompts.schema_messages(prof, "es"), ensure_ascii=False)
    for value in _personal_values(tables["clientes_ficticios"]):
        assert value not in sent


def test_numbers_in_european_and_currency_formats():
    s = pd.Series(["29,90 €", "1.234,50", "$29", "CLI-0001", "12.5%"])
    assert profiling.to_number(s).tolist()[:3] == [29.9, 1234.5, 29.0]
    assert pd.isna(profiling.to_number(s)[3])


# --------------------------------------------------------------------------- #
# Mapping: synonym rules, validation, AI answer checked by Python
# --------------------------------------------------------------------------- #
def test_synonym_rules_map_a_spanish_export(tables):
    m = schema_map.guess_mapping(profiling.profile(tables, FIXTURE.name))
    assert (m.segment, m.price, m.signup_date, m.churn_date) == ("tipo_cliente", "cuota_mensual_eur", "fecha_alta", "fecha_baja")
    assert m.status == "estado" and m.churn_values == ["Baja"]
    assert m.extra_dimensions[0] == "motivo_baja"
    assert schema_map.validate_mapping(tables, m) == []


def test_ai_mapping_is_used_when_it_fits_the_data(tables):
    prof = profiling.profile(tables, FIXTURE.name)
    answer = {"table": "clientes_ficticios", "segment": "plan_contratado", "price": "cuota_mensual_eur",
              "signup_date": "fecha_alta", "churn_date": "fecha_baja", "extra_dimensions": ["canal_captacion"],
              "explanations": {"segment": "Plans group customers by need."}}
    m, event = agents.run_schema_reader(tables, prof, "en", FakeClient(answer))
    assert m.segment == "plan_contratado" and event["engine"] == "openrouter"
    assert "model_mapping_rejected" not in event


def test_ai_mapping_with_a_missing_column_falls_back_to_rules(tables):
    prof = profiling.profile(tables, FIXTURE.name)
    answer = {"table": "clientes_ficticios", "price": "monthly_fee", "signup_date": "fecha_alta"}
    m, event = agents.run_schema_reader(tables, prof, "en", FakeClient(answer))
    assert m.price == "cuota_mensual_eur"  # rules
    assert event["model_mapping_rejected"] and "monthly_fee" in m.warnings[0]


def test_validation_rejects_wrong_roles(tables):
    m = schema_map.ColumnMapping(table="clientes_ficticios", price="estado", signup_date="provincia")
    problems = schema_map.validate_mapping(tables, m)
    assert any("price" in p for p in problems) and any("date" in p for p in problems)


def test_file_without_price_or_date_is_explained():
    raw = b"nombre,ciudad\nAna,Madrid\nLuis,Sevilla\n"
    tabs = profiling.load_tables(raw, "x.csv")
    with pytest.raises(ValueError, match="price"):
        agents.run_schema_reader(tabs, profiling.profile(tabs, "x.csv"), "en", None)


# --------------------------------------------------------------------------- #
# Normalisation
# --------------------------------------------------------------------------- #
def test_status_is_used_when_there_is_no_churn_date(tables):
    df = tables["clientes_ficticios"].drop(columns=["fecha_baja", "mes_baja"])
    tabs = {"t": df}
    m = schema_map.ColumnMapping(table="t", segment="tipo_cliente", price="cuota_mensual_eur", signup_date="fecha_alta",
                                 status="estado", churn_values=["Baja"], status_date="ultima_actualizacion")
    s = dbm.summarize(schema_map.normalize(tabs, m), "t")
    assert s.active_customers == int((df["estado"] != "Baja").sum())  # "Suspendido" stays active


def test_price_bands_when_there_is_no_segment(tables):
    m = schema_map.ColumnMapping(table="clientes_ficticios", price="cuota_mensual_eur", signup_date="fecha_alta",
                                 churn_date="fecha_baja")
    s = dbm.summarize(schema_map.normalize(tables, m, "en"), "x")
    assert len(s.segments) == 3 and all("price" in x.name for x in s.segments)


def test_many_segments_are_grouped_into_others(tables):
    m = schema_map.ColumnMapping(table="clientes_ficticios", segment="plan_contratado", price="cuota_mensual_eur",
                                 signup_date="fecha_alta", churn_date="fecha_baja")
    s = dbm.summarize(schema_map.normalize(tables, m, "es"), "x")
    assert len(s.segments) == 5 and "Otros" in [x.name for x in s.segments]
    assert abs(sum(x.share_pct for x in s.segments) - 100) < 0.5


def test_breakdowns_and_filter(tables):
    m = schema_map.guess_mapping(profiling.profile(tables, FIXTURE.name))
    s = dbm.summarize(schema_map.normalize(tables, m), "x")
    b = s.segments[0].breakdowns["motivo_baja"]
    assert b.scope == "churned" and 0 < b.top[0][1] <= 100
    assert "breakdowns" in json.dumps(s.for_prompt())
    flt = schema_map.SegmentFilter(column="plan_contratado", values=["Corporate"])
    only = dbm.summarize(schema_map.normalize(tables, m, flt=flt), "x")
    assert [x.name for x in only.segments] == ["Enterprise"] and only.current_price > 1000


# --------------------------------------------------------------------------- #
# App: welcome page, upload of a foreign export, editable mapping
# --------------------------------------------------------------------------- #
def _app(lang: str = "es") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["lang"] = lang
    at.run()
    assert not at.exception
    return at


def _is_cover(at: AppTest) -> bool:
    return any("pp-cover" in h.proto.body for h in at.get("html"))


def test_welcome_page_until_data_is_loaded():
    at = _app("en")
    assert _is_cover(at) and len(at.expander) == 0
    assert at.sidebar.file_uploader  # the sidebar is there from the start
    at.button(key="cover_linguabox").click().run()
    assert not _is_cover(at) and at.session_state["summary"].source == "linguabox"
    at.sidebar.pills[0].set_value(None).run()  # deselecting the example goes back
    assert _is_cover(at)


def test_upload_foreign_export_then_edit_the_mapping():
    at = _app("es")
    at.file_uploader[0].set_value((FIXTURE.name, FIXTURE.read_bytes(), "text/csv")).run()
    assert not at.exception and not _is_cover(at)
    ss = at.session_state
    assert ss["mapping"].segment == "tipo_cliente" and ss["schema_event"]["notice"] == "schema_nokey"
    assert ss["in_customers"] == ss["summary"].active_customers
    # Fees vary a lot by segment here, so each segment keeps its own average fee
    # and today's revenue in phase 4 matches the database's MRR.
    assert all(s["avg_price"] for s in ss["segs"])
    enterprise = next(s for s in ss["summary"].segments if s.name == "Enterprise")
    assert enterprise.avg_price > 1000
    assert any(e.label == "Cómo hemos leído tus datos" for e in at.expander)

    mv = ss["map_version"]
    at.selectbox(key=f"map_segment_{mv}").set_value("plan_contratado").run()
    next(b for b in at.button if b.label.startswith("Aplicar")).click().run()
    assert not at.exception and ss["map_error"] is None
    assert ss["mapping"].segment == "plan_contratado"
    assert ss["schema_event"]["founder_edited"] is True

    at.text_input(key="in_name").input("Servicio ficticio").run()
    at.text_area(key="in_value").input("Suscripción ficticia para pruebas automáticas.").run()
    at.number_input(key="in_new_price").set_value(ss["in_price"] * 1.1).run()
    next(b for b in at.button if "Analizar" in b.label).click().run()
    assert ss["stage"] == 3, ss["error"]
    data = ss["data"]
    assert data.current_mrr == pytest.approx(ss["summary"].mrr, rel=0.02)
    trace = ss["trace"].data
    assert [e["step"] for e in trace["events"]][:4] == ["input", "database", "schema", "interpreter"]
    dumped = json.dumps(trace, default=str, ensure_ascii=False)
    df = pd.read_csv(FIXTURE)
    assert not any(v in dumped for v in _personal_values(df))  # no names or e-mails in the trace


def test_failing_models_read_the_columns_with_rules(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def boom(self, messages, schema):
        raise LLMError("all failed", attempts=[{"model": "x:free", "error": "429"}])

    monkeypatch.setattr("pricepulse.llm.OpenRouterClient.complete_json", boom)
    at = _app("en")
    at.file_uploader[0].set_value((FIXTURE.name, FIXTURE.read_bytes(), "text/csv")).run()
    assert not at.exception
    assert at.session_state["schema_event"]["notice"] == "schema_failed"
    assert at.session_state["mapping"].price == "cuota_mensual_eur"
