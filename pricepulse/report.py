"""Markdown report of a finished run, for the founder to keep or share."""

from __future__ import annotations

from .finance import ScenarioResult
from .i18n import t
from .schemas import AnalysisResult, BusinessInput, HumanDecision, StrategyResult


def money(value: float | None, currency: str) -> str:
    if value is None:
        return "—"
    return f"{value:,.0f} {currency}"


def build_report(
    data: BusinessInput,
    analysis: AnalysisResult,
    decision: HumanDecision,
    results: dict[str, ScenarioResult],
    strategy: StrategyResult | None,
    lang: str,
    mode: str,
    run_id: str,
) -> str:
    L = lambda k, **kw: t(lang, k, **kw)  # noqa: E731
    c = data.currency
    lines = [
        f"# PricePulse AI · {data.service_name}",
        "",
        f"- {L('current_price')}: {data.current_price:g} {c} → {L('new_price')}: {data.new_price:g} {c} "
        f"({data.price_change_pct:+.1f}%)",
        f"- {L('customers')}: {data.active_customers}",
        f"- {L('objective')}: {L('obj_' + decision.objective)}",
        f"- {L('sidebar_mode')}: {mode} · run `{run_id}`",
        "",
        f"## {L('p4_title')}",
        "",
        f"| | {L('today')} | {L('scenario_pessimistic')} | {L('scenario_expected')} | {L('scenario_optimistic')} |",
        "|---|---|---|---|---|",
    ]
    p, e, o = results["pessimistic"], results["expected"], results["optimistic"]
    lines.append(
        f"| {L('mrr_after')} | {money(p.mrr_before, c)} | {money(p.mrr_after, c)} ({p.mrr_delta_pct:+.1f}%) | "
        f"{money(e.mrr_after, c)} ({e.mrr_delta_pct:+.1f}%) | {money(o.mrr_after, c)} ({o.mrr_delta_pct:+.1f}%) |"
    )
    lines.append(
        f"| {L('customers_lost')} | 0 | {p.customers_lost:.0f} | {e.customers_lost:.0f} | {o.customers_lost:.0f} |"
    )
    if data.gross_margin_pct is not None:
        lines.append(
            f"| {L('gp_after')} | {money(p.gross_profit_before, c)} | {money(p.gross_profit_after, c)} | "
            f"{money(e.gross_profit_after, c)} | {money(o.gross_profit_after, c)} |"
        )
    lines += ["", f"## {L('p3_title')}", ""]
    for s in decision.segments:
        lines.append(
            f"- **{s.segment}** ({s.share_pct:g}%): {s.pessimistic:g}% / **{s.expected:g}%** / {s.optimistic:g}%"
        )
        for obj in s.kept_objections:
            lines.append(f"  - {obj}")
    if decision.founder_notes:
        lines += ["", f"> {decision.founder_notes}"]

    lines += ["", f"## {L('p2_title')}", ""]
    for a in analysis.segments:
        lines += [
            f"### {a.segment}",
            f"- {L('reaction')}: {a.likely_reaction}",
            f"- {L('reasoning')}: {a.reasoning}",
            f"- {L('ai_range')}: {a.retention_low:g}–{a.retention_high:g}% ({L('confidence')}: {L('conf_' + a.confidence)})",
            "",
        ]
    if analysis.assumptions_to_verify:
        lines.append(f"**{L('assumptions')}**")
        lines += [f"- {x}" for x in analysis.assumptions_to_verify]

    if strategy is not None:
        lines += ["", f"## {L('plan_title')}", "", f"_{L('plan_caption')}_", ""]
        for m in strategy.segment_messaging:
            lines += [f"### {m.segment}", f"{m.key_message}", ""]
            for r in m.objection_responses:
                lines.append(f"- *{r.objection}* → {r.response}")
            lines.append("")
        lines += [
            f"### {L('email')}",
            f"**{L('subject')}:** {strategy.email_subject}",
            "",
            strategy.email_body,
            "",
            f"### {L('tips')}",
        ]
        lines += [f"- {x}" for x in strategy.rollout_tips]
    lines += ["", "---", L("footer")]
    return "\n".join(lines)
