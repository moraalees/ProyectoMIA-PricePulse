"""PricePulse AI · Streamlit app.

Flow: 1 inputs (+ customer database) → 2 analyst agent (LLM) → 3 human
checkpoint (mandatory) → 4 deterministic finance + strategist agent (drafts).

The stage machine lives in ``st.session_state["stage"]``. Stage 4 can only be
reached through the validate button of stage 3, which builds a
``HumanDecision``; the finance engine and the strategist both require it.

The AI mode is decided by the server: with an OpenRouter key in st.secrets or
.env the agents use free models; without one (or if every free model fails)
the app falls back to the rule-based demo and says so on screen.
"""

from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv
from pydantic import ValidationError

from pricepulse import agents, autofill, data as dbm, demo, estimates, finance, profiling, schema_map
from pricepulse.i18n import t
from pricepulse.llm import DEFAULT_MODELS, LLMError, OpenRouterClient
from pricepulse.pdf_report import build_pdf
from pricepulse.report import money
from pricepulse.schemas import BusinessInput, HumanDecision, SegmentDecision
from pricepulse.trace import Trace

load_dotenv()

# --------------------------------------------------------------------------- #
# Session state (initialised in one place)
# --------------------------------------------------------------------------- #
DEFAULTS = {
    "lang": "en",
    "stage": 1,
    "example": None,       # no example at start: the welcome page shows first
    "data": None,
    "analysis": None,
    "proposal": None,
    "decision": None,
    "results": None,
    "verdict": None,
    "strategy": None,
    "trace": None,
    "error": None,
    "notice": None,
    "summary": None,       # DataSummary of the loaded customer database
    "db_error": None,
    "segs": [],
    "editor_version": 0,
    "hitl_version": 0,
    "uploader_version": 0,
    "interp": None,        # last draft from the data interpreter (uploaded databases)
    "autofill": {},        # last value written automatically into each form field
    "auto_desc": {},       # same, for segment descriptions (by lower-case name)
    "tables": None,        # uploaded database as DataFrames (in memory only)
    "profile": None,       # its column profile (what the schema reader sees)
    "mapping": None,       # which column plays each role
    "schema_event": None,  # schema reader trace event
    "seg_filter": None,    # optional "analyse only these values" filter
    "map_error": None,
    "map_version": 0,
    "upload_name": "",
}
NONE = "—"
MAP_ROLES = ("segment", "price", "signup_date", "churn_date", "status", "plan", "customer_id", "usage", "tickets", "nps")
CURRENCIES = ["EUR", "USD", "GBP", "MXN", "COP", "ARS", "CLP"]
FORM_KEYS = ("in_name", "in_value", "in_change", "in_currency", "in_price", "in_new_price",
             "in_customers", "in_use_margin", "in_margin", "in_notes")
FIELD_LABEL = {
    "in_name": "f_service_name", "in_value": "f_value_prop", "in_change": "f_change_type",
    "in_new_price": "f_new_price", "in_notes": "f_notes", "in_currency": "f_currency",
    "in_margin": "f_margin", "in_customers": "f_customers", "in_price": "f_price",
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def L(key: str, **kw) -> str:
    return t(st.session_state.lang, key, **kw)


st.set_page_config(
    page_title=L("page_title"),
    page_icon=":material/monitor_heart:",
    layout="wide",
)


def loc(text: str) -> str:
    """Localise displayed numbers for Spanish and French."""
    lang = st.session_state.lang
    if lang not in ("es", "fr"):
        return text
    thousands = "." if lang == "es" else " "
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", thousands)


def fmt_money(value: float | None, currency: str) -> str:
    return loc(money(value, currency))


def num(value: float | None, digits: int = 1) -> str:
    return "—" if value is None else loc(f"{value:,.{digits}f}")


def grid(n: int, per_row: int = 3) -> list:
    """Cells for ``n`` cards, ``per_row`` per row; columns stack on phones."""
    cells = []
    for start in range(0, n, per_row):
        cells += st.columns(per_row, gap="small")[: min(per_row, n - start)]
    return cells


def pct(value: float | None, digits: int = 1) -> str:
    return "—" if value is None else f"{num(value, digits)} %"


def _secret(name: str) -> str:
    try:
        value = st.secrets.get(name, "")
    except Exception:  # no secrets.toml
        value = ""
    return value or os.getenv(name, "")


def make_client() -> OpenRouterClient | None:
    """Real AI when the server has a key; otherwise None (rule-based demo)."""
    key = _secret("OPENROUTER_API_KEY")
    if not key:
        return None
    models = _secret("OPENROUTER_MODELS") or ", ".join(DEFAULT_MODELS)
    return OpenRouterClient(key, models.split(","))


# --------------------------------------------------------------------------- #
# Input helpers
# --------------------------------------------------------------------------- #
def _seg_key(field: str, i: int) -> str:
    return f"seg_{field}_{i}_{st.session_state.editor_version}"


def sync_segs() -> None:
    """Copy the segment widgets back into ``segs`` (before adding/removing rows)."""
    segs = []
    for i, s in enumerate(st.session_state.segs):
        segs.append({
            "name": st.session_state.get(_seg_key("name", i), s["name"]),
            "share_pct": st.session_state.get(_seg_key("share", i), s["share_pct"]),
            "description": st.session_state.get(_seg_key("desc", i), s["description"]),
            "avg_price": st.session_state.get(_seg_key("price", i), s.get("avg_price")),
        })
    st.session_state.segs = segs


def set_segs(segs: list[dict]) -> None:
    st.session_state.segs = [dict(s) for s in segs]
    st.session_state.editor_version += 1


def add_segment() -> None:
    sync_segs()
    set_segs(st.session_state.segs + [{"name": "", "share_pct": 0.0, "description": "", "avg_price": None}])


def remove_segment(i: int) -> None:
    sync_segs()
    segs = st.session_state.segs
    set_segs(segs[:i] + segs[i + 1:])


BLANK_FORM = {
    "in_name": "", "in_value": "", "in_change": "increase", "in_currency": "EUR", "in_price": 10.0,
    "in_new_price": 11.0, "in_customers": 100, "in_use_margin": False, "in_margin": 70.0, "in_notes": "",
}


def clear_mapped() -> None:
    st.session_state.update(tables=None, profile=None, mapping=None, schema_event=None, seg_filter=None, map_error=None)


def load_example() -> None:
    key = st.session_state.example
    if key is None:
        # Deselecting the example goes back to the welcome page.
        if st.session_state.summary is not None and st.session_state.summary.synthetic:
            st.session_state.update(summary=None, interp=None)
        return
    lang = st.session_state.lang
    ex = demo.EXAMPLES[key][lang]
    st.session_state.in_name = ex["service_name"]
    st.session_state.in_value = ex["value_proposition"]
    st.session_state.in_change = ex["change_type"]
    st.session_state.in_currency = ex["currency"]
    st.session_state.in_price = ex["current_price"]
    st.session_state.in_new_price = ex["new_price"]
    st.session_state.in_customers = ex["active_customers"]
    st.session_state.in_use_margin = ex["gross_margin_pct"] is not None
    st.session_state.in_margin = ex["gross_margin_pct"] or 70.0
    st.session_state.in_notes = ex["change_notes"]
    set_segs([{**s, "share_pct": float(s["share_pct"])} for s in ex["segments"]])
    st.session_state.autofill = {k: st.session_state[k] for k in FORM_KEYS}
    st.session_state.auto_desc = {s["name"].strip().lower(): s["description"] for s in ex["segments"]}
    st.session_state.interp = None
    clear_mapped()
    try:
        st.session_state.summary = demo.example_summary(key, lang)
        st.session_state.db_error = None
    except dbm.DataError as exc:
        st.session_state.summary = None
        st.session_state.db_error = str(exc)
    st.session_state.uploader_version += 1  # clear any uploaded file


def pick_example(key: str) -> None:
    st.session_state.example = key
    load_example()


def read_schema(tables: dict, prof) -> tuple:
    """Schema reader with AI when there is a key; synonym rules otherwise or if it fails."""
    client = make_client()
    notice = None if client else "schema_nokey"
    try:
        mapping, event = agents.run_schema_reader(tables, prof, st.session_state.lang, client)
    except LLMError as exc:
        mapping, event = agents.run_schema_reader(tables, prof, st.session_state.lang, None)
        event.update(error=str(exc), attempts=exc.attempts)
        notice = "schema_failed"
    if "model_mapping_rejected" in event:
        notice = "schema_rejected"
    event["notice"] = notice
    return mapping, event


def mapped_summary(mapping, flt) -> dbm.DataSummary:
    conn = schema_map.normalize(st.session_state.tables, mapping, st.session_state.lang, flt)
    try:
        return dbm.summarize(conn, st.session_state.upload_name)
    finally:
        conn.close()


def on_upload() -> None:
    file = st.session_state.get(f"uploader_{st.session_state.uploader_version}")
    if file is None:
        return
    raw = file.getvalue()
    try:
        with st.spinner(L("reading_db"), show_time=True):
            tables = profiling.load_tables(raw, file.name)
        if schema_map.is_template(tables):
            # Already in PricePulse's template: read it directly, no AI needed.
            conn = dbm.open_csv(raw) if file.name.lower().endswith(".csv") else dbm.open_bytes(raw)
            summary = dbm.summarize(conn, file.name)
            conn.close()
            clear_mapped()
        else:
            with st.spinner(L("reading_columns"), show_time=True):
                prof = profiling.profile(tables, file.name)
                mapping, event = read_schema(tables, prof)
            st.session_state.update(tables=tables, profile=prof, upload_name=file.name, seg_filter=None, map_error=None)
            with st.spinner(L("computing_metrics"), show_time=True):
                summary = mapped_summary(mapping, None)
            event["final_mapping"] = mapping
            st.session_state.update(mapping=mapping, schema_event=event)
            st.session_state.map_version += 1
    except (profiling.LoadError, dbm.DataError, ValueError) as exc:
        st.session_state.db_error = str(exc)
        return
    use_summary(summary)


def use_summary(summary: dbm.DataSummary) -> None:
    """Show a newly read database: facts from Python, then the AI draft of the rest."""
    st.session_state.update(summary=summary, db_error=None, example=None)
    # Facts computed in Python always replace the form numbers and segments.
    sync_segs()
    old = {s["name"].strip().lower(): s["description"] for s in st.session_state.segs}
    facts = {"in_customers": summary.active_customers, "in_price": summary.current_price}
    biz = summary.business
    if biz and biz.currency in CURRENCIES:
        facts["in_currency"] = biz.currency
    if biz and biz.gross_margin_pct is not None:
        facts.update(in_use_margin=True, in_margin=biz.gross_margin_pct)
    elif autofill.is_free(st.session_state.in_use_margin, st.session_state.autofill.get("in_use_margin")):
        facts["in_use_margin"] = False  # the previous example's margin is not this business's
    st.session_state.update(facts)
    st.session_state.autofill.update(facts)
    fees = [s.avg_price for s in summary.segments if s.avg_price]
    fees_vary = bool(fees) and max(fees) > 1.05 * min(fees) or abs(summary.mrr - summary.active_customers * summary.current_price) > 0.05 * summary.mrr
    set_segs([
        {"name": s.name, "share_pct": s.share_pct, "description": old.get(s.name.strip().lower(), ""),
         # Own fee per segment only when fees really differ (real exports); examples keep one price.
         "avg_price": s.avg_price if fees_vary else None}
        for s in summary.segments[:5]
    ])
    interpret_db(data_filled=[FIELD_LABEL[k] for k in facts if k in FIELD_LABEL] + ["f_segments"])


def _mk(role: str) -> str:
    return f"map_{role}_{st.session_state.map_version}"


def apply_mapping() -> None:
    """Rebuild the metrics with the mapping the founder edited, then redraft the form."""
    old = st.session_state.mapping
    get = st.session_state.get
    none = lambda v: None if v in (None, NONE) else v  # noqa: E731
    try:
        mapping = schema_map.ColumnMapping(
            table=get(_mk("table"), old.table),
            **{r: none(get(_mk(r))) for r in MAP_ROLES},
            churn_values=get(_mk("churn_values"), []) if none(get(_mk("status"))) else [],
            status_date=none(get(_mk("status_date"))) if none(get(_mk("status"))) else None,
            annual_values=get(_mk("annual_values"), []) if none(get(_mk("plan"))) else [],
            extra_dimensions=get(_mk("extra_dimensions"), []),
            price_changes=old.price_changes if get(_mk("table"), old.table) == old.table else None,
            explanations=old.explanations,
            warnings=[],
        )
    except ValidationError:
        st.session_state.map_error = [L("map_required")]
        return
    problems = schema_map.validate_mapping(st.session_state.tables, mapping)
    if problems:
        st.session_state.map_error = problems
        return
    fcol = none(get(_mk("filter_col")))
    fvals = get(_mk("filter_vals"), []) if fcol else []
    flt = schema_map.SegmentFilter(column=fcol, values=fvals) if fcol and fvals else None
    try:
        with st.spinner(L("computing_metrics"), show_time=True):
            summary = mapped_summary(mapping, flt)
    except (dbm.DataError, ValueError) as exc:
        st.session_state.map_error = [str(exc)]
        return
    event = st.session_state.schema_event
    event.update(final_mapping=mapping, filter=flt, founder_edited=mapping.model_dump() != old.model_dump())
    st.session_state.update(mapping=mapping, seg_filter=flt, map_error=None)
    use_summary(summary)


def interpret_db(data_filled: list[str] | None = None) -> None:
    """Draft the rest of the form from the database (AI, or rules without a key).

    Fields the founder already wrote are kept (see ``pricepulse.autofill``).
    """
    summary = st.session_state.summary
    if summary is None:
        return
    lang = st.session_state.lang
    client = make_client()
    margin = st.session_state.in_margin if st.session_state.in_use_margin else None
    notice = None if client else "interp_nokey"
    with st.spinner(L("interpreting"), show_time=True):
        try:
            result, event = agents.run_interpreter(summary, lang, client, st.session_state.in_currency, margin)
        except LLMError as exc:
            result, event = agents.run_interpreter(summary, lang, None, st.session_state.in_currency, margin)
            event.update(engine="rule-based demo (fallback)", error=str(exc), attempts=exc.attempts)
            notice = "interp_failed"
    option = agents.option_for(result, event["price_options"])
    proposed = {
        "in_name": result.service_name,
        "in_value": result.value_proposition,
        "in_notes": result.change_notes,
        "in_change": result.change_type,
        "in_new_price": option.new_price if option else st.session_state.in_price,
    }
    current = {k: st.session_state[k] for k in proposed}
    updates, filled, kept = autofill.merge_fields(current, st.session_state.autofill, proposed)
    st.session_state.update(updates)
    st.session_state.autofill.update(updates)

    sync_segs()
    descs = {s.segment.strip().lower(): s.description for s in result.segments}
    segs, seg_filled, _ = autofill.merge_segments(st.session_state.segs, st.session_state.auto_desc, descs)
    for s in segs:
        key = s["name"].strip().lower()
        if key in descs and s["description"] == descs[key]:
            st.session_state.auto_desc[key] = descs[key]
    set_segs(segs)

    shown = [FIELD_LABEL[k] for k in filled if updates.get(k) not in (None, "")]
    if option is None and "f_new_price" in shown:
        shown.remove("f_new_price")  # only reset to today's price, nothing proposed
    st.session_state.interp = {
        "engine": "demo" if event["engine"].startswith("rule") else "ai",
        "notice": notice,
        "filled": (data_filled or []) + shown,
        "seg_filled": seg_filled,
        "kept": [FIELD_LABEL[k] for k in kept],
        "option": option,
        "reason": result.price_reason,
        "warnings": result.data_warnings,
        "proposed": {k: v for k, v in proposed.items() if v not in (None, "")},
        "event": event,
    }


def remove_db() -> None:
    st.session_state.update(summary=None, db_error=None, example=None, interp=None)
    clear_mapped()
    st.session_state.uploader_version += 1


def reset_run() -> None:
    for k in ("data", "analysis", "proposal", "decision", "results", "verdict", "strategy", "trace", "error", "notice"):
        st.session_state[k] = None
    st.session_state.stage = 1
    st.session_state.hitl_version += 1


def on_lang_change() -> None:
    if st.session_state.stage == 1 and st.session_state.example:
        load_example()


if "in_name" not in st.session_state:
    st.session_state.update(BLANK_FORM)
    st.session_state.autofill = dict(BLANK_FORM)
    load_example()


# --------------------------------------------------------------------------- #
# Sidebar: examples, customer database, restart
# --------------------------------------------------------------------------- #
with st.sidebar:
    locked_inputs = st.session_state.stage > 1
    st.pills(
        L("example"),
        options=list(demo.EXAMPLES.keys()),
        format_func=lambda k: demo.EXAMPLES[k][st.session_state.lang]["label"],
        key="example",
        on_change=load_example,
        disabled=locked_inputs,
        help=L("example_none"),
    )
    st.divider()
    st.file_uploader(
        L("upload_db"),
        type=["db", "sqlite", "csv"],
        key=f"uploader_{st.session_state.uploader_version}",
        on_change=on_upload,
        help=L("upload_db_help"),
        disabled=locked_inputs,
    )
    if st.session_state.db_error:
        st.error(st.session_state.db_error, title=L("db_error"), icon=":material/error:")
    with st.container(horizontal=True):
        st.download_button(
            L("template_csv"), dbm.csv_template(), file_name="pricepulse_customers_template.csv",
            mime="text/csv", icon=":material/download:", help=L("template_help"),
        )
        if st.session_state.summary is not None and not locked_inputs:
            st.button(L("db_remove"), icon=":material/delete:", on_click=remove_db)
    st.divider()
    st.button(L("restart"), icon=":material/restart_alt:", on_click=reset_run, width="stretch")
    st.caption(f":material/lock: {L('privacy')}")


# --------------------------------------------------------------------------- #
# Header: language selector (top right) + hero with stepper + global styles
# --------------------------------------------------------------------------- #
with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small"):
    st.markdown(":material/translate:")
    st.selectbox(
        L("language"),
        options=["es", "en", "fr"],
        format_func=lambda code: {"es": "Español", "en": "English", "fr": "Français"}[code],
        key="lang",
        on_change=on_lang_change,
        label_visibility="collapsed",
        help=L("lang_toggle_help"),
        width=160,
    )
steps = L("steps").split("|")
stage = st.session_state.stage
step_html = "".join(
    f'<li class="{"done" if i + 1 < stage else "now" if i + 1 == stage else ""}"><b>{i + 1}</b>{name}</li>'
    for i, name in enumerate(steps)
)
st.html(
    f"""
<style>
.pp-hero {{ border-bottom: 2px solid #1B1A17; padding-bottom: .9rem; margin-bottom: .4rem; }}
.pp-hero .kicker {{ font-family: 'IBM Plex Mono', monospace; font-size: .72rem; letter-spacing: .14em;
  text-transform: uppercase; color: #C93A22; }}
.pp-hero h1 {{ font-family: 'Bricolage Grotesque', sans-serif; font-weight: 800; font-size: clamp(2rem, 4vw, 3.1rem);
  line-height: 1; margin: .25rem 0 .4rem; color: #1B1A17; letter-spacing: -.02em; }}
.pp-hero h1 span {{ background: #C93A22; color: #F4F1E8; padding: 0 .3rem; }}
.pp-hero p {{ margin: 0; color: #3A3630; font-size: 1.02rem; }}
.pp-steps {{ list-style: none; display: flex; flex-wrap: wrap; gap: .4rem; padding: 0; margin: .9rem 0 0; }}
.pp-steps li {{ font-family: 'IBM Plex Mono', monospace; font-size: .78rem; border: 1.5px solid #1B1A17;
  padding: .25rem .6rem; color: #6E685C; border-color: #D6CFBC; }}
.pp-steps li b {{ margin-right: .4rem; }}
.pp-steps li.done {{ color: #1E7F78; border-color: #1E7F78; }}
.pp-steps li.now {{ background: #1B1A17; color: #F4F1E8; border-color: #1B1A17; }}
.st-key-lang [data-baseweb="select"] > div {{ border: 1.5px solid #1B1A17; background: #F4F1E8; color: #1B1A17;
  font-family: 'IBM Plex Mono', monospace; font-weight: 600; min-height: 2.2rem; }}
.st-key-lang [data-baseweb="select"] span {{ color: #1B1A17; font-family: 'IBM Plex Mono', monospace; font-size: .85rem; }}
.st-key-lang [data-baseweb="select"] svg {{ fill: #1B1A17; }}
/* Waiting message: centred over a veil instead of a small inline spinner. */
div[data-testid="stSpinner"] {{ position: fixed !important; inset: 0 !important; z-index: 1000100;
  display: flex !important; align-items: center; justify-content: center;
  background: rgba(244, 241, 232, .82); backdrop-filter: blur(2px); width: 100vw !important; height: 100vh !important;
  margin: 0 !important; }}
div[data-testid="stSpinner"] > div {{ background: #1B1A17; color: #F4F1E8; padding: 1.1rem 1.5rem;
  box-shadow: 6px 6px 0 #C93A22; font-family: 'IBM Plex Mono', monospace; font-size: .95rem; max-width: min(90vw, 30rem); }}
div[data-testid="stSpinner"] i, div[data-testid="stSpinner"] svg {{ color: #F4F1E8; border-color: #F4F1E8 #F4F1E8 transparent; }}
/* Long objections wrap instead of being cut with an ellipsis. */
[data-testid="stCheckbox"] .stMarkdownEllipsis, [data-testid="stCheckbox"] .stMarkdownEllipsis p {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
.pp-mini {{ font-size: .86rem; line-height: 1.45; color: #3A3630; }}
.pp-mini b {{ color: #1B1A17; }}
</style>
<div class="pp-hero">
  <div class="kicker">{L("kicker")}</div>
  <h1>Price<span>Pulse</span></h1>
  <p>{L("tagline")}</p>
  <ol class="pp-steps" aria-label="{L("progress_label")}">{step_html}</ol>
</div>
"""
)


# --------------------------------------------------------------------------- #
# Phase 1 · inputs + customer database
# --------------------------------------------------------------------------- #
def read_inputs() -> BusinessInput:
    sync_segs()
    segments = [
        {
            "name": str(s["name"] or "").strip(),
            "share_pct": float(s["share_pct"] or 0),
            "description": str(s["description"] or "").strip(),
            "avg_price": float(s["avg_price"]) if s.get("avg_price") else None,
        }
        for s in st.session_state.segs
        if str(s["name"] or "").strip()
    ]
    return BusinessInput(
        service_name=st.session_state.in_name,
        value_proposition=st.session_state.in_value,
        change_type=st.session_state.in_change,
        currency=st.session_state.in_currency,
        current_price=st.session_state.in_price,
        new_price=st.session_state.in_new_price,
        active_customers=int(st.session_state.in_customers),
        gross_margin_pct=st.session_state.in_margin if st.session_state.in_use_margin else None,
        change_notes=st.session_state.in_notes,
        segments=segments,
    )


def run_analysis() -> None:
    try:
        data = read_inputs()
    except ValidationError as exc:
        st.session_state.error = ("invalid", [e["msg"].removeprefix("Value error, ") for e in exc.errors()])
        return
    summary = st.session_state.summary
    lang = st.session_state.lang
    client = make_client()
    trace = Trace(mode="live" if client else "demo", lang=lang, models=client.models if client else [])
    notice = None if client else "demo_auto_nokey"
    interp = st.session_state.interp
    interp_event = None
    schema_event = st.session_state.schema_event if summary is not None and not summary.synthetic else None
    if interp is not None and summary is not None:
        # What the interpreter proposed vs what the founder left in the form.
        changed = [k for k, v in interp["proposed"].items() if st.session_state.get(k) != v]
        interp_event = {**interp["event"], "founder_changed_fields": changed}
    with st.spinner(L("analyzing"), show_time=True):
        try:
            analysis = agents.run_analyst(data, lang, trace, client, summary, interp_event, schema_event)
        except LLMError as exc:
            # Every free model failed: keep the founder moving with the labelled demo.
            trace.log("analyst_failed", error=str(exc), attempts=exc.attempts)
            trace.data["mode"] = "demo"
            analysis = demo.demo_analysis(data, lang, summary)
            trace.log("analyst", engine="rule-based demo (fallback)", output=analysis)
            notice = "demo_auto_failed"
    proposal = estimates.propose(data, analysis, summary)
    trace.log("proposal", engine="python (deterministic)", proposal=proposal)
    st.session_state.update(
        data=data, analysis=analysis, proposal=proposal, trace=trace, error=None, notice=notice, stage=3
    )
    st.session_state.hitl_version += 1


def render_database(summary: dbm.DataSummary) -> None:
    with st.container(border=True):
        st.markdown(f"**:material/database: {L('db_title')}**")
        if summary.synthetic:
            st.badge(L("db_synthetic"), icon=":material/science:", color="violet")
        st.caption(L("db_source", source=summary.source, months=summary.months_of_history, as_of=summary.as_of))
        with st.container(horizontal=True):
            st.metric(L("db_active"), num(summary.active_customers, 0), border=True)
            st.metric(L("db_mrr"), fmt_money(summary.mrr, st.session_state.in_currency), border=True)
            st.metric(L("db_churn"), f"{num(summary.monthly_churn_pct)} %", border=True)
            st.metric(L("db_signups"), num(summary.signups_per_month), border=True)
        for c in summary.price_changes:
            st.caption(
                ":material/history: " + L(
                    "db_past_change", date=c.change_date, old=num(c.old_price, 2), new=num(c.new_price, 2),
                    pct=loc(f"{c.price_change_pct:+.1f}"), signups=f"{num(c.signups_change_pct)} %" if c.signups_change_pct is not None else "—",
                )
            )
        for cell, s in zip(grid(len(summary.segments)), summary.segments, strict=True):
            r = s.price_reactions[-1] if s.price_reactions else None
            lines = [
                f"<b>{s.name}</b> · {num(s.active, 0)} ({num(s.share_pct, 0)} %)",
                f"{L('db_churn')}: <b>{num(s.monthly_churn_pct)} %</b>",
                f"{L('db_tenure')}: <b>{num(s.avg_tenure_months, 0)}</b>",
                f"{L('db_nps')}: <b>{num(s.avg_nps)}</b> · {L('db_annual')}: <b>{pct(s.annual_plan_pct, 0)}</b>",
                f"{L('db_failed')}: <b>{pct(s.failed_payment_pct)}</b> · {L('db_usage')}: <b>{num(s.avg_usage)}</b>",
            ]
            for dim, b in s.breakdowns.items():
                vals = ", ".join(f"{v} {num(p_, 0)} %" for v, p_ in b.top[:2])
                lines.append(f"{dim}{L('db_among_churned') if b.scope == 'churned' else ''}: <b>{vals}</b>")
            if r:
                lines.append(f"{L('db_past')}: <b>{num(r.churn_pct)} %</b> ({loc(f'{r.price_change_pct:+.1f}')} %)")
            with cell, st.container(border=True, height="stretch"):
                st.html(f'<div class="pp-mini">{"<br>".join(lines)}</div>')
        st.caption(f":material/edit: {L('db_prefill')}")


def _md(text: str) -> str:
    """Model text shown as markdown: no accidental LaTeX or emphasis."""
    return text.replace("$", "\\$").replace("*", "\\*")


def render_interp(interp: dict, locked: bool) -> None:
    title = L("interp_title_ai" if interp["engine"] == "ai" else "interp_title_demo")
    with st.container(border=True):
        st.markdown(f"**:material/auto_awesome: {title}**")
        st.caption(L("interp_review"))
        if interp["notice"]:
            st.caption(f":material/info: {L(interp['notice'])}")
        items = [L(k) for k in interp["filled"]]
        if interp["seg_filled"]:
            items.append(L("f_seg_desc", n=interp["seg_filled"]))
        if items:
            st.markdown(f":material/edit_note: {L('interp_filled')}: " + ", ".join(items) + ".")
        if interp["kept"]:
            st.caption(L("interp_kept", fields=", ".join(L(k) for k in interp["kept"])))
        opt = interp["option"]
        if opt is not None:
            head = f"{L('interp_price')}: {fmt_money(opt.new_price, st.session_state.in_currency)} ({loc(f'{opt.change_pct:+.1f}')} %)"
        else:
            head = L("interp_no_price")
        st.markdown(f":material/sell: **{head}.** {_md(interp['reason'])}")
        if interp["warnings"]:
            st.markdown(
                f":material/report: **{L('interp_warnings')}**\n" + "\n".join(f"- {_md(w)}" for w in interp["warnings"])
            )
        if not locked:
            st.button(L("reinterpret"), icon=":material/refresh:", on_click=interpret_db, help=L("reinterpret_help"))


def render_mapping(locked: bool) -> None:
    """Editable 'how we read your data' box (only for databases outside the template)."""
    mapping: schema_map.ColumnMapping = st.session_state.mapping
    prof = st.session_state.profile
    event = st.session_state.schema_event or {}
    ai = event.get("engine") == "openrouter" and "model_mapping_rejected" not in event
    with st.expander(L("map_title"), icon=":material/table_view:", expanded=False):
        st.caption(L("map_ai" if ai else "map_rules"))
        if event.get("notice"):
            st.caption(f":material/info: {L(event['notice'])}")
        tables = [t.name for t in prof.tables]
        table = mapping.table
        if len(tables) > 1:
            table = st.selectbox(L("map_table"), tables, index=tables.index(mapping.table), key=_mk("table"), disabled=locked)
        tp = prof.table(table)
        usable = [c for c in tp.columns if not c.personal]
        names = [c.name for c in usable]
        cats = [c.name for c in usable if c.kind == "category"]

        def pick(role: str, options: list[str], required: bool = False) -> str | None:
            opts = options if required else [NONE, *options]
            cur = getattr(mapping, role) if table == mapping.table else None
            idx = opts.index(cur) if cur in opts else 0
            return st.selectbox(L("role_" + role), opts, index=idx, key=_mk(role), disabled=locked,
                                help=mapping.explanations.get(role) or None)

        for cell, role in zip(grid(len(MAP_ROLES)), MAP_ROLES, strict=True):
            with cell:
                pick(role, names, required=role in ("price", "signup_date"))

        status = st.session_state.get(_mk("status"), NONE)
        if status not in (None, NONE):
            col = tp.column(status)
            values = [v for v, _ in (col.top_values or [])]
            c1, c2 = st.columns(2)
            c1.multiselect(L("map_churn_values"), values, default=[v for v in mapping.churn_values if v in values],
                           key=_mk("churn_values"), disabled=locked)
            dates = [NONE] + [c.name for c in usable if c.kind == "date"]
            c2.selectbox(L("map_status_date"), dates, index=dates.index(mapping.status_date) if mapping.status_date in dates else 0,
                         key=_mk("status_date"), disabled=locked, help=L("map_status_date_help"))
        plan = st.session_state.get(_mk("plan"), NONE)
        if plan not in (None, NONE):
            col = tp.column(plan)
            values = [v for v, _ in (col.top_values or [])]
            st.multiselect(L("map_annual_values"), values, default=[v for v in mapping.annual_values if v in values],
                           key=_mk("annual_values"), disabled=locked, help=L("map_annual_help"))
        st.multiselect(L("map_extra"), cats, default=[c for c in mapping.extra_dimensions if c in cats],
                       max_selections=3, key=_mk("extra_dimensions"), disabled=locked, help=L("map_extra_help"))

        st.markdown(f"**:material/filter_alt: {L('map_filter')}**")
        flt = st.session_state.seg_filter
        fc1, fc2 = st.columns([1, 2])
        fopts = [NONE, *cats]
        fcur = flt.column if flt else NONE
        fcol = fc1.selectbox(L("map_filter_col"), fopts, index=fopts.index(fcur) if fcur in fopts else 0,
                             key=_mk("filter_col"), disabled=locked)
        if fcol not in (None, NONE):
            col = tp.column(fcol)
            values = [v for v, _ in (col.top_values or [])]
            fc2.multiselect(L("map_filter_vals"), values, default=[v for v in (flt.values if flt else []) if v in values],
                            key=_mk("filter_vals"), disabled=locked)
        st.caption(L("map_filter_help"))

        warnings = schema_map.mapping_warnings(st.session_state.tables, mapping, st.session_state.lang) + mapping.warnings
        if warnings:
            st.markdown(f":material/report: **{L('interp_warnings')}**\n" + "\n".join(f"- {_md(w)}" for w in dict.fromkeys(warnings)))
        if prof and any(c.personal for t in prof.tables for c in t.columns):
            hidden = [c.name for t in prof.tables for c in t.columns if c.personal]
            st.caption(f":material/visibility_off: {L('map_personal', cols=', '.join(hidden))}")
        if st.session_state.map_error:
            st.error("\n".join(f"- {e}" for e in st.session_state.map_error), icon=":material/error:")
        if not locked:
            st.button(L("map_apply"), icon=":material/check:", on_click=apply_mapping, type="secondary")


def render_cover() -> None:
    """Welcome page, shown until an example or a database is loaded."""
    st.html(
        f"""
<style>
.pp-cover {{ margin: 1.2rem 0 .6rem; }}
.pp-cover h2 {{ font-family: 'Bricolage Grotesque', sans-serif; font-weight: 800; font-size: clamp(1.6rem, 3vw, 2.3rem);
  line-height: 1.1; margin: 0 0 .6rem; color: #1B1A17; letter-spacing: -.01em; max-width: 34ch; }}
.pp-cover p.lead {{ font-size: 1.05rem; color: #3A3630; max-width: 62ch; margin: 0 0 1.2rem; }}
.pp-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .8rem; }}
.pp-card {{ border: 1.5px solid #1B1A17; background: #FBF9F3; padding: 1rem 1.1rem; box-shadow: 4px 4px 0 #1B1A17; }}
.pp-card b {{ font-family: 'IBM Plex Mono', monospace; font-size: .78rem; letter-spacing: .1em; color: #C93A22; }}
.pp-card h3 {{ font-family: 'Bricolage Grotesque', sans-serif; font-size: 1.12rem; margin: .3rem 0 .35rem; color: #1B1A17; }}
.pp-card p {{ margin: 0; font-size: .92rem; color: #3A3630; line-height: 1.45; }}
</style>
<div class="pp-cover">
  <h2>{L("cover_title")}</h2>
  <p class="lead">{L("cover_lead")}</p>
  <div class="pp-cards">
    <div class="pp-card"><b>01</b><h3>{L("cover_s1_t")}</h3><p>{L("cover_s1")}</p></div>
    <div class="pp-card"><b>02</b><h3>{L("cover_s2_t")}</h3><p>{L("cover_s2")}</p></div>
    <div class="pp-card"><b>03</b><h3>{L("cover_s3_t")}</h3><p>{L("cover_s3")}</p></div>
  </div>
</div>
"""
    )
    st.subheader(L("cover_start"), anchor=False)
    with st.container(horizontal=True):
        for key in demo.EXAMPLES:
            st.button(demo.EXAMPLES[key][st.session_state.lang]["label"], key=f"cover_{key}", icon=":material/play_arrow:",
                      on_click=pick_example, args=(key,))
    st.info(L("cover_upload"), icon=":material/upload_file:")
    st.caption(f":material/lock: {L('cover_privacy')}")


if st.session_state.summary is None and stage == 1:
    render_cover()
    if st.session_state.db_error:
        st.error(st.session_state.db_error, title=L("db_error"), icon=":material/error:")
    st.stop()

with st.expander(L("p1_title"), expanded=stage == 1, icon=":material/edit_note:"):
    locked = stage > 1
    summary = st.session_state.summary
    if summary is not None:
        render_database(summary)
        if st.session_state.interp is not None:
            render_interp(st.session_state.interp, locked)
        if st.session_state.mapping is not None and st.session_state.profile is not None:
            render_mapping(locked)
    else:
        st.info(L("db_none"), icon=":material/database:")

    c1, c2 = st.columns([2, 3])
    with c1:
        st.text_input(L("service_name"), key="in_name", disabled=locked)
        st.segmented_control(
            L("change_type"),
            options=["increase", "decrease", "restructure"],
            format_func=lambda x: L("ct_" + x),
            key="in_change",
            required=True,
            disabled=locked,
        )
    with c2:
        st.text_area(L("value_prop"), key="in_value", help=L("value_prop_help"), height=110, disabled=locked)

    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.selectbox(L("currency"), CURRENCIES, key="in_currency", disabled=locked)
        st.number_input(L("current_price"), min_value=0.01, step=1.0, key="in_price", disabled=locked)
        st.number_input(L("new_price"), min_value=0.01, step=1.0, key="in_new_price", disabled=locked)
        st.number_input(L("customers"), min_value=1, step=10, key="in_customers", disabled=locked)
    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.toggle(L("use_margin"), key="in_use_margin", disabled=locked)
        st.number_input(
            L("margin"), min_value=0.0, max_value=100.0, step=1.0, key="in_margin",
            help=L("margin_help"), disabled=locked or not st.session_state.in_use_margin,
        )
    st.text_input(L("notes"), key="in_notes", help=L("notes_help"), disabled=locked)

    st.subheader(L("segments"), help=L("segments_help"), anchor=False)
    segs = st.session_state.segs
    total = 0.0
    for cell, (i, s) in zip(grid(len(segs)), enumerate(segs), strict=True):
        with cell, st.container(border=True):
            with st.container(horizontal=True, vertical_alignment="bottom"):
                st.text_input(L("segment_n", n=i + 1), value=s["name"], key=_seg_key("name", i), max_chars=60, disabled=locked)
                share = st.number_input(
                    L("seg_share"), min_value=0.0, max_value=100.0, step=1.0, value=float(s["share_pct"]),
                    key=_seg_key("share", i), disabled=locked, width=120, format="%.0f",
                )
            total += share or 0
            st.text_area(L("seg_desc"), value=s["description"], key=_seg_key("desc", i), max_chars=400, height=90, disabled=locked)
            st.number_input(
                L("seg_price", cur=st.session_state.in_currency), min_value=0.0, step=1.0, value=s.get("avg_price"),
                key=_seg_key("price", i), disabled=locked, width=200, format="%.2f", placeholder=L("seg_price_ph"),
                help=L("seg_price_help"),
            )
            if not locked and len(segs) > 1:
                st.button(L("remove_segment"), key=f"rm_seg_{i}_{st.session_state.editor_version}",
                          icon=":material/close:", type="tertiary", on_click=remove_segment, args=(i,))
    with st.container(horizontal=True, vertical_alignment="center"):
        if not locked and len(segs) < 5:
            st.button(L("add_segment"), icon=":material/add:", on_click=add_segment)
        ok_total = abs(total - 100) <= 0.5
        st.caption(f"{L('share_total')}: :{'green' if ok_total else 'red'}[**{num(total, 0)} %**]")
    if summary is not None:
        names = [str(s["name"]).strip() for s in segs if str(s["name"]).strip()]
        missing = [n for n in names if summary.segment(n) is None]
        if missing:
            st.warning(L("db_mismatch", names=", ".join(missing)), icon=":material/link_off:")

    if not locked:
        st.button(L("analyze"), type="primary", icon=":material/psychology:", on_click=run_analysis)

err = st.session_state.error
if err and err[0] == "invalid":
    st.error("\n".join(f"- {m}" for m in err[1]), title=L("invalid"), icon=":material/error:")

if stage == 1:
    st.caption(L("footer"))
    st.stop()


# --------------------------------------------------------------------------- #
# Phases 2 + 3 · AI proposal next to the human decision
# --------------------------------------------------------------------------- #
data: BusinessInput = st.session_state.data
analysis = st.session_state.analysis
proposal: estimates.Proposal = st.session_state.proposal
trace: Trace = st.session_state.trace
summary = st.session_state.summary
hv = st.session_state.hitl_version
locked_hitl = stage >= 4
cur = data.currency

content_lang = trace.data["language"]
if content_lang != st.session_state.lang:
    st.info(L("lang_content_note", orig=L("lang_name_" + content_lang)), icon=":material/translate:")

st.header(L("p3_title"), anchor=False)
st.caption(f":material/pan_tool: {L('p3_caption')}  ·  {L('p2_caption')}")
if trace.data["mode"] == "demo":
    st.badge(L("demo_badge"), icon=":material/toys:", color="orange")
if st.session_state.notice:
    st.info(L(st.session_state.notice), icon=":material/info:")

be_rev = finance.breakeven_retention_revenue(data)
be_profit = finance.breakeven_retention_profit(data)
with st.container(border=True):
    st.markdown(
        ":material/balance: "
        + (L("breakeven_rev", v=num(be_rev)) if be_rev <= 100 else L("breakeven_rev_impossible", v=num(be_rev)))
    )
    if be_profit is not None:
        st.markdown(
            ":material/savings: "
            + (L("breakeven_profit_inf") if be_profit == float("inf") else L("breakeven_profit", v=num(be_profit)))
        )

seg_by_name = {s.name: s for s in data.segments}
defaults_untouched = True
segment_inputs = []
for i, a in enumerate(analysis.segments):
    seg = seg_by_name[a.segment]
    est = proposal.retention.get(a.segment)
    stats = summary.segment(a.segment) if summary else None
    with st.container(border=True):
        left, right = st.columns([1.15, 1], gap="large")
        with left:
            st.subheader(f"{a.segment} · {num(seg.share_pct, 0)} %", anchor=False)
            with st.container(horizontal=True):
                conf_color = {"low": "red", "medium": "orange", "high": "green"}[a.confidence]
                st.badge(f"{L('ai_range')}: {num(a.retention_low, 0)}–{num(a.retention_high, 0)} %", icon=":material/smart_toy:", color="gray")
                st.badge(f"{L('confidence')}: {L('conf_' + a.confidence)}", color=conf_color)
                if est is not None:
                    st.badge(L("data_estimate", e=num(est.expected), l=num(est.low, 0), h=num(est.high, 0)),
                             icon=":material/database:", color="blue")
            st.markdown(f"**{L('reaction')}.** {a.likely_reaction}")
            st.markdown(f"**{L('reasoning')}.** {a.reasoning}")
            if a.evidence_from_input:
                st.caption(f"{L('evidence')}: " + " · ".join(a.evidence_from_input))
            if stats is not None and est is not None:
                st.caption(
                    ":material/database: "
                    + L("data_stats_line", churn=num(stats.monthly_churn_pct), tenure=num(stats.avg_tenure_months, 0),
                        nps=num(stats.avg_nps), annual=num(stats.annual_plan_pct, 0))
                    + "  \n" + L("data_estimate_line", base=num(est.baseline_churn_pct), extra=num(est.price_churn_pct))
                )
        with right:
            st.markdown(f"**{L('objections_title')}**")
            kept = [
                o for j, o in enumerate(a.objections)
                if st.checkbox(o, value=True, key=f"obj_{i}_{j}_{hv}", disabled=locked_hitl)
            ]
            extra = st.text_input(L("add_objection"), key=f"objnew_{i}_{hv}", placeholder=L("add_objection_ph"),
                                  disabled=locked_hitl)
            if extra.strip():
                kept.append(extra.strip())
            default_rng = (int(round(a.retention_low)), int(round(a.retention_high)))
            default_exp = int(round((a.retention_low + a.retention_high) / 2))
            rng = st.slider(L("ret_range"), 0, 100, value=default_rng, key=f"rng_{i}_{hv}", disabled=locked_hitl)
            exp = st.slider(L("ret_expected"), 0, 100, value=default_exp, key=f"exp_{i}_{hv}", disabled=locked_hitl)
            if tuple(rng) != default_rng or exp != default_exp or kept != a.objections:
                defaults_untouched = False
            segment_inputs.append((a.segment, seg.share_pct, rng, exp, kept))

if analysis.assumptions_to_verify or analysis.overall_risk:
    with st.container(border=True):
        st.markdown(f"**:material/fact_check: {L('assumptions')}**")
        for x in analysis.assumptions_to_verify:
            st.markdown(f"- {x}")
        if analysis.overall_risk:
            st.caption(f"{L('overall_risk')}: {analysis.overall_risk}")

# Proposed estimates (objective + new customers), computed from the database.
with st.container(border=True):
    st.markdown(f"**:material/calculate: {L('est_title')}**")
    st.caption(L("est_caption") if proposal.has_data else L("est_caption_nodata"))
    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        objective = st.segmented_control(
            L("objective"),
            options=["minimize_churn", "maximize_margin"],
            format_func=lambda x: L("obj_" + x) + (f" · {L('proposed')}" if x == proposal.objective else ""),
            default=proposal.objective,
            required=True,
            key=f"objective_{hv}",
            disabled=locked_hitl,
        )
        st.markdown(
            ":material/lightbulb: " + L("est_obj_" + proposal.objective_reason,
                                        b=num(proposal.blended_retention), be=num(proposal.breakeven_target))
        )
        if objective == "maximize_margin" and data.gross_margin_pct is None:
            st.caption(f":material/info: {L('obj_no_margin')}")
    with c2:
        st.markdown(f"**{L('acquisition')}**", help=L("acquisition_help"))
        acq = {}
        for col, sc in zip(st.columns(3, gap="small"), finance.SCENARIOS, strict=True):
            with col:
                acq[sc] = st.number_input(
                    L("scenario_" + sc), min_value=0.0, max_value=200.0, step=0.5, format="%.1f",
                    value=float(proposal.acquisition_pct[sc]), key=f"acq_{sc}_{hv}", disabled=locked_hitl,
                )
        basis = proposal.acquisition_basis
        if basis == "increase":
            hist = summary.price_changes[-1].signups_change_pct if summary and summary.price_changes else None
            why = L("est_acq_increase", s=num(hist)) if hist is not None else L("est_acq_increase_plain")
        elif basis == "decrease_history":
            n = proposal.acquisition_pct["expected"] * data.active_customers / 100
            why = L("est_acq_decrease_history", m=num(proposal.signups_per_month), e=num(proposal.signup_elasticity, 2), n=num(n, 0))
        else:
            why = L("est_acq_" + basis)
        st.caption(f":material/lightbulb: {why}")
    if objective != proposal.objective or any(abs(acq[s] - proposal.acquisition_pct[s]) > 1e-9 for s in acq):
        defaults_untouched = False

with st.container(border=True):
    notes = st.text_area(L("founder_notes"), help=L("founder_notes_help"), key=f"notes_{hv}", height=90, disabled=locked_hitl)
    reviewed = st.checkbox(L("reviewed"), key=f"reviewed_{hv}", disabled=locked_hitl)
    confirm_unchanged = True
    if defaults_untouched and not locked_hitl:
        st.warning(L("unchanged_warn"), icon=":material/psychology_alt:")
        confirm_unchanged = st.checkbox(L("unchanged_confirm"), key=f"confirm_{hv}")

    if not locked_hitl:
        problems = [L("order_error", seg=s) for s, _, r, e, _ in segment_inputs if not (r[0] <= e <= r[1])]
        if not reviewed:
            problems.append(L("need_review"))
        ready = not problems and confirm_unchanged
        with st.container(horizontal=True, vertical_alignment="center"):
            clicked = st.button(L("validate"), type="primary", icon=":material/verified:", disabled=not ready)
            for p in problems:
                st.caption(f":red[{p}]")
        if clicked and ready:
            decision = HumanDecision(
                segments=[
                    SegmentDecision(segment=s, share_pct=sh, pessimistic=r[0], expected=e, optimistic=r[1], kept_objections=k)
                    for s, sh, r, e, k in segment_inputs
                ],
                objective=objective,
                acquisition_pct=acq,
                founder_notes=notes,
                edited_vs_ai=not defaults_untouched,
            )
            trace.log(
                "human_checkpoint",
                decision=decision,
                ai_suggestions=[
                    {"segment": a.segment, "retention_low": a.retention_low, "retention_high": a.retention_high, "objections": a.objections}
                    for a in analysis.segments
                ],
                proposed_objective=proposal.objective,
                proposed_acquisition_pct=proposal.acquisition_pct,
            )
            results, verdict = agents.run_finance(data, decision, trace)
            st.session_state.update(decision=decision, results=results, verdict=verdict, strategy=None, stage=4)
            st.rerun()
    else:

        def edit_decision() -> None:
            st.session_state.update(stage=3, decision=None, results=None, verdict=None, strategy=None)
            st.session_state.trace.log("human_reopened_checkpoint")

        st.button(L("back"), icon=":material/undo:", on_click=edit_decision)

if stage < 4:
    st.caption(L("footer"))
    st.stop()


# --------------------------------------------------------------------------- #
# Phase 4 · deterministic results + strategist drafts
# --------------------------------------------------------------------------- #
decision: HumanDecision = st.session_state.decision
results: dict[str, finance.ScenarioResult] = st.session_state.results
verdict = st.session_state.verdict

st.header(L("p4_title"), anchor=False)
cols = st.columns(3)
for col, sc in zip(cols, finance.SCENARIOS, strict=True):
    r = results[sc]
    with col, st.container(border=True, height="stretch"):
        st.markdown(f"**{L('scenario_' + sc)}**")
        st.metric(L("mrr_after"), fmt_money(r.mrr_after, cur), loc(f"{r.mrr_delta:+,.0f} {cur} ({r.mrr_delta_pct:+.1f} %)"))
        st.metric(L("customers_lost"), num(r.customers_lost, 0), loc(f"{-r.customers_lost / r.customers_before * 100:.1f} %"))
        if r.customers_acquired:
            st.metric(L("customers_new"), num(r.customers_acquired, 0))
        if r.gross_profit_after is not None:
            st.metric(L("gp_after"), fmt_money(r.gross_profit_after, cur), loc(f"{r.gross_profit_delta_pct:+.1f} %"))

mrr_today = round(results["expected"].mrr_before)
bars = [{"value": mrr_today, "itemStyle": {"color": "#8A8374"}}] + [
    {
        "value": round(results[sc].mrr_after),
        "itemStyle": {"color": "#1E7F78" if results[sc].mrr_after >= mrr_today else "#C93A22"},
    }
    for sc in finance.SCENARIOS
]
st.echarts_chart(
    {
        "title": {"text": L("chart_title"), "left": 0, "textStyle": {"fontSize": 14}},
        "tooltip": {"trigger": "axis", "valueFormatter": f"%,d {cur}"},
        "grid": {"left": 70, "right": 20, "top": 50, "bottom": 30},
        "xAxis": {"type": "category", "data": [L("today")] + [L("scenario_" + sc) for sc in finance.SCENARIOS]},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "bar",
                "name": L("mrr_after"),
                "data": bars,
                "barWidth": "45%",
                "label": {"show": True, "position": "top"},
                "markLine": {
                    "symbol": "none",
                    "lineStyle": {"type": "dashed", "color": "#1B1A17"},
                    "label": {"formatter": L("today")},
                    "data": [{"yAxis": mrr_today}],
                },
            }
        ],
    },
    height=320,
    alt=L("chart_alt"),
)

st.subheader(L("seg_table"), anchor=False)
for cell, o in zip(grid(len(results["expected"].segments)), results["expected"].segments, strict=True):
    with cell, st.container(border=True, height="stretch"):
        st.html(
            '<div class="pp-mini">'
            f"<b>{o.segment}</b><br>"
            f"{L('col_fee')}: <b>{loc(f'{o.price_before:,.2f}')} → {loc(f'{o.price_after:,.2f}')} {cur}</b><br>"
            f"{L('col_before')}: <b>{num(o.customers_before, 0)}</b><br>"
            f"{L('col_retained')}: <b>{num(o.customers_retained, 0)}</b> · {L('col_lost')}: <b>{num(o.customers_lost, 0)}</b><br>"
            f"{L('col_retention')}: <b>{num(o.retention_pct)} %</b><br>"
            f"{L('col_mrr_after')}: <b>{fmt_money(o.mrr_after, cur)}</b>"
            "</div>"
        )

with st.container(border=True):
    st.markdown(f"**:material/insights: {L('facts')}**")
    metric_name = L("metric_" + verdict["metric"])
    if verdict["scenarios_with_gain"]:
        names = ", ".join(L("scenario_" + s) for s in verdict["scenarios_with_gain"])
        st.markdown(L("fact_gain", metric=metric_name, list=names))
    else:
        st.markdown(L("fact_none", metric=metric_name))
    st.markdown(L("fact_churn", n=num(verdict["expected_customers_lost"], 0), p=num(verdict["expected_churn_pct"])))
    if verdict["margin_objective_without_margin_data"]:
        st.caption(L("obj_no_margin"))


def run_strategy() -> None:
    tr: Trace = st.session_state.trace
    client = make_client() if tr.data["mode"] == "live" else None
    args = (st.session_state.data, st.session_state.decision, st.session_state.results, st.session_state.lang, tr)
    with st.spinner(L("drafting"), show_time=True):
        try:
            strategy = agents.run_strategist(*args, client)
        except LLMError as exc:
            tr.log("strategist_failed", error=str(exc), attempts=exc.attempts)
            strategy = agents.run_strategist(*args, None)
            st.session_state.notice = "demo_auto_failed"
    st.session_state.update(strategy=strategy, error=None)


strategy = st.session_state.strategy
if strategy is None:
    st.button(L("draft"), type="primary", icon=":material/edit:", on_click=run_strategy)
else:
    st.header(L("plan_title"), anchor=False)
    st.info(L("plan_caption"), icon=":material/front_hand:")
    for m in strategy.segment_messaging:
        with st.expander(m.segment, icon=":material/groups:"):
            st.markdown(f"**{L('key_message')}.** {m.key_message}")
            for r in m.objection_responses:
                st.markdown(f"- *{r.objection}*  \n  → {r.response}")
    with st.container(border=True):
        st.markdown(f"**:material/mail: {L('email')}**")
        st.text_input(L("subject"), value=strategy.email_subject, key="email_subject")
        st.text_area(L("email"), value=strategy.email_body, height=280, key="email_body", label_visibility="collapsed")
    if strategy.rollout_tips:
        st.markdown(f"**{L('tips')}**")
        for tip in strategy.rollout_tips:
            st.markdown(f"- {tip}")

# PDF report (the trace is kept internally and in docs/traces, not shown here).
pdf_bytes = build_pdf(
    data, analysis, decision, results, strategy, st.session_state.lang, trace.data["mode"], trace.run_id, summary
)
st.download_button(
    L("download_report"), pdf_bytes, file_name=f"pricepulse_{data.service_name}_{trace.run_id}.pdf",
    mime="application/pdf", icon=":material/picture_as_pdf:", on_click="ignore",
)

st.caption(L("footer"))
