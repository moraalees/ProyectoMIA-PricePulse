"""PDF report of a finished run (what the founder downloads).

Built with fpdf2 and its core fonts, so no font files are shipped. Core fonts
are Latin-1, which covers Spanish and English; the few symbols outside it
(€, arrows, typographic dashes) are mapped to plain equivalents.
"""

from __future__ import annotations

from datetime import date

from fpdf import FPDF
from fpdf.fonts import FontFace

from .data import DataSummary
from .finance import SCENARIOS, ScenarioResult
from .i18n import t
from .schemas import AnalysisResult, BusinessInput, HumanDecision, StrategyResult

INK = (27, 26, 23)
RED = (201, 58, 34)
TEAL = (30, 127, 120)
MUTED = (110, 104, 92)
PAPER = (244, 241, 232)

_MAP = {
    "€": "EUR", "→": "->", "←": "<-", "↔": "<->", "–": "-", "—": "-", "…": "...",
    "“": '"', "”": '"', "‘": "'", "’": "'", "•": "-", "≤": "<=", "≥": ">=", " ": " ",
}


def clean(text: object) -> str:
    s = str(text)
    for a, b in _MAP.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


def _money(value: float | None, currency: str, lang: str) -> str:
    if value is None:
        return "-"
    s = f"{value:,.0f}"
    if lang == "es":
        s = s.replace(",", ".")
    elif lang == "fr":
        s = s.replace(",", " ")
    return f"{s} {currency}"


def _num(value: float, lang: str, digits: int = 1) -> str:
    s = f"{value:.{digits}f}"
    return s.replace(".", ",") if lang in ("es", "fr") else s


class _Doc(FPDF):
    def __init__(self, footer_text: str):
        super().__init__(format="A4")
        self.footer_text = footer_text
        self.set_margins(16, 16, 16)
        self.set_auto_page_break(True, margin=18)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(*MUTED)
        self.cell(0, 5, clean(f"{self.footer_text}   ·   {self.page_no()}/{{nb}}"), align="C")


def build_pdf(
    data: BusinessInput,
    analysis: AnalysisResult,
    decision: HumanDecision,
    results: dict[str, ScenarioResult],
    strategy: StrategyResult | None,
    lang: str,
    mode: str,
    run_id: str,
    summary: DataSummary | None = None,
) -> bytes:
    L = lambda k, **kw: t(lang, k, **kw)  # noqa: E731
    c = data.currency
    pdf = _Doc(L("pdf_footer"))
    pdf.alias_nb_pages()
    pdf.add_page()
    w = pdf.epw

    def h1(text: str) -> None:
        pdf.set_font("Helvetica", "B", 20)
        pdf.set_text_color(*INK)
        pdf.multi_cell(w, 9, clean(text), new_x="LMARGIN", new_y="NEXT")

    def h2(text: str) -> None:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 12.5)
        pdf.set_text_color(*RED)
        pdf.multi_cell(w, 7, clean(text), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*INK)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + w, pdf.get_y())
        pdf.ln(2)

    def h3(text: str) -> None:
        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(*INK)
        pdf.multi_cell(w, 5.5, clean(text), new_x="LMARGIN", new_y="NEXT")

    def para(text: str, size: float = 9.5, color=INK, style: str = "") -> None:
        pdf.set_font("Helvetica", style, size)
        pdf.set_text_color(*color)
        pdf.multi_cell(w, 5, clean(text), markdown=True, new_x="LMARGIN", new_y="NEXT")

    def bullet(text: str) -> None:
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(*INK)
        pdf.cell(5, 5, "-")
        pdf.multi_cell(w - 5, 5, clean(text), markdown=True, new_x="LMARGIN", new_y="NEXT")

    def table(rows: list[list[str]], widths: tuple | None = None) -> None:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*INK)
        pdf.set_draw_color(214, 207, 188)
        head = FontFace(emphasis="BOLD", color=PAPER, fill_color=INK)
        with pdf.table(
            col_widths=widths, headings_style=head, line_height=5.5, text_align="LEFT",
            borders_layout="HORIZONTAL_LINES", padding=1.2,
        ) as tb:
            for r in rows:
                row = tb.row()
                for cell in r:
                    row.cell(clean(cell))
        pdf.ln(2)

    # Title
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_text_color(*RED)
    pdf.cell(w, 5, clean(L("kicker").upper()), new_x="LMARGIN", new_y="NEXT")
    h1(f"{data.service_name}: {L('pdf_title')}")
    mode_txt = L("pdf_mode_live") if mode == "live" else L("pdf_mode_demo")
    para(f"{date.today().isoformat()}  ·  {mode_txt}  ·  {L('pdf_run')} {run_id}", 8.5, MUTED)

    # Business
    h2(L("pdf_business"))
    table([
        [L("pdf_field"), L("pdf_value")],
        [L("change_type"), L("ct_" + data.change_type)],
        [L("current_price"), f"{_num(data.current_price, lang, 2)} {c}"],
        [L("new_price"), f"{_num(data.new_price, lang, 2)} {c} ({_num(data.price_change_pct, lang)} %)"],
        [L("customers"), str(data.active_customers)],
        [L("margin"), f"{_num(data.gross_margin_pct, lang, 0)} %" if data.gross_margin_pct is not None else "-"],
    ], (1, 1.4))

    if summary is not None:
        h2(L("db_title"))
        if summary.synthetic:
            para(L("db_synthetic"), 8.5, MUTED, "I")
        para(L("pdf_db_line", source=summary.source, months=summary.months_of_history, as_of=summary.as_of,
               churn=_num(summary.monthly_churn_pct, lang), signups=_num(summary.signups_per_month, lang)), 9)
        rows = [[L("col_segment"), L("db_active"), L("db_churn"), L("db_tenure"), L("db_nps"), L("db_annual"), L("db_past")]]
        for s in summary.segments:
            r = s.price_reactions[-1] if s.price_reactions else None
            rows.append([
                s.name, str(s.active), f"{_num(s.monthly_churn_pct, lang)} %", _num(s.avg_tenure_months, lang, 0),
                _num(s.avg_nps, lang) if s.avg_nps is not None else "-", f"{_num(s.annual_plan_pct, lang, 0)} %",
                f"{_num(r.churn_pct, lang)} % ({_num(r.price_change_pct, lang)} %)" if r else "-",
            ])
        table(rows, (2.2, 1, 1.1, 1.1, 0.9, 1.1, 1.8))

    # Results
    h2(L("p4_title"))
    head = ["", L("today")] + [L("scenario_" + s) for s in SCENARIOS]
    p = results["pessimistic"]
    rows = [head]
    rows.append([L("mrr_after"), _money(p.mrr_before, c, lang)] + [
        f"{_money(results[s].mrr_after, c, lang)} ({_num(results[s].mrr_delta_pct, lang)} %)" for s in SCENARIOS
    ])
    rows.append([L("customers_lost"), "0"] + [f"{results[s].customers_lost:.0f}" for s in SCENARIOS])
    rows.append([L("customers_new"), "0"] + [f"{results[s].customers_acquired:.0f}" for s in SCENARIOS])
    rows.append([L("customers_after"), str(data.active_customers)] + [f"{results[s].customers_after:.0f}" for s in SCENARIOS])
    if data.gross_margin_pct is not None:
        rows.append([L("gp_after"), _money(p.gross_profit_before, c, lang)] + [
            _money(results[s].gross_profit_after, c, lang) for s in SCENARIOS
        ])
    table(rows, (1.6, 1.1, 1.4, 1.4, 1.4))

    h3(L("seg_table"))
    rows = [[L("col_segment"), L("col_fee"), L("col_before"), L("col_retained"), L("col_lost"), L("col_retention"), L("col_mrr_after")]]
    for o in results["expected"].segments:
        rows.append([o.segment, f"{_num(o.price_before, lang, 2)} > {_num(o.price_after, lang, 2)}", f"{o.customers_before:.0f}", f"{o.customers_retained:.0f}", f"{o.customers_lost:.0f}",
                     f"{_num(o.retention_pct, lang)} %", _money(o.mrr_after, c, lang)])
    table(rows, (1.8, 1.5, 1, 1, 1, 1, 1.3))

    # Human decision
    h2(L("p3_title"))
    para(f"**{L('objective')}:** {L('obj_' + decision.objective)}")
    acq = ", ".join(f"{L('scenario_' + s)} {_num(decision.acquisition_pct.get(s, 0), lang)} %" for s in SCENARIOS)
    para(f"**{L('acquisition')}:** {acq}")
    for s in decision.segments:
        h3(f"{s.segment} ({_num(s.share_pct, lang, 0)} %)")
        para(L("pdf_ret_line", p=_num(s.pessimistic, lang, 0), e=_num(s.expected, lang, 0), o=_num(s.optimistic, lang, 0)))
        for obj in s.kept_objections:
            bullet(obj)
    if decision.founder_notes:
        h3(L("founder_notes"))
        para(decision.founder_notes, 9.5, INK, "I")

    # AI analysis
    h2(L("p2_title"))
    for a in analysis.segments:
        h3(a.segment)
        para(f"**{L('reaction')}.** {a.likely_reaction}")
        para(f"**{L('reasoning')}.** {a.reasoning}")
        if a.evidence_from_input:
            para(f"{L('evidence')}: " + " · ".join(a.evidence_from_input), 8.5, MUTED)
        para(f"{L('ai_range')}: {_num(a.retention_low, lang, 0)}-{_num(a.retention_high, lang, 0)} % "
             f"({L('confidence')}: {L('conf_' + a.confidence)})", 8.5, MUTED)
    if analysis.assumptions_to_verify:
        h3(L("assumptions"))
        for x in analysis.assumptions_to_verify:
            bullet(x)

    # Communication plan
    if strategy is not None:
        h2(L("plan_title"))
        para(L("plan_caption"), 8.5, MUTED, "I")
        for m in strategy.segment_messaging:
            h3(m.segment)
            para(f"**{L('key_message')}.** {m.key_message}")
            for r in m.objection_responses:
                bullet(f"{r.objection} -> {r.response}")
        h3(L("email"))
        para(f"**{L('subject')}:** {strategy.email_subject}")
        pdf.ln(1)
        pdf.set_fill_color(*PAPER)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(*INK)
        pdf.multi_cell(w, 5, clean(strategy.email_body), fill=True, padding=3, new_x="LMARGIN", new_y="NEXT")
        if strategy.rollout_tips:
            h3(L("tips"))
            for tip in strategy.rollout_tips:
                bullet(tip)

    return bytes(pdf.output())
