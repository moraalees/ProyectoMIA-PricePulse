"""The agent steps, shared by the Streamlit app and the scripts.

The pipeline is split on purpose so the human checkpoint sits between
``run_analyst`` and ``run_strategist``: nothing in this module can go from the
analysis to the final numbers or drafts without a ``HumanDecision``.
"""

from __future__ import annotations

from . import demo, estimates, finance, prompts, schema_map
from .data import DataSummary
from .llm import CallInfo, OpenRouterClient
from .schemas import (
    AnalysisResult,
    BusinessInput,
    DataInterpretation,
    HumanDecision,
    SegmentAnalysis,
    SegmentDescription,
    StrategyResult,
)
from .trace import Trace


def _scenario_summary(results: dict[str, finance.ScenarioResult], currency: str) -> dict:
    return {
        name: {
            "customers_lost": round(r.customers_lost),
            "customers_after": round(r.customers_after),
            "mrr_before": round(r.mrr_before, 2),
            "mrr_after": round(r.mrr_after, 2),
            "mrr_delta_pct": round(r.mrr_delta_pct, 1),
            "currency": currency,
        }
        for name, r in results.items()
    }


def run_schema_reader(
    tables: dict, profile, lang: str, client: OpenRouterClient | None
) -> tuple[schema_map.ColumnMapping, dict]:
    """Decide which column plays each role. Returns the mapping and a trace event.

    The model sees the profile only (no personal values, no rows). Python
    validates the answer against the data; if it does not hold, the synonym
    rules are used and the reason is kept as a warning. Raises ``LLMError``
    if every free model fails (the app then uses the rules too).
    """
    event: dict = {"profile_sent": profile.for_prompt()}
    proposed = None
    if client is not None:
        messages = prompts.schema_messages(profile, lang)
        proposed, info = client.complete_json(messages, schema_map.ColumnMapping)
        event.update(engine="openrouter", prompt=messages, call=info.to_dict(), model_mapping=proposed)
        problems = schema_map.validate_mapping(tables, proposed)
        if not problems:
            return proposed, event
        event["model_mapping_rejected"] = problems
    else:
        event["engine"] = "synonym rules (no AI)"
    guess = schema_map.guess_mapping(profile)
    if guess is None or schema_map.validate_mapping(tables, guess):
        raise ValueError(
            "Could not find a monthly price and a sign-up date in this file."
            if guess is None else "; ".join(schema_map.validate_mapping(tables, guess))
        )
    if proposed is not None:
        guess.warnings = [*problems, *guess.warnings]
    event["rules_mapping"] = guess
    return guess, event


def run_interpreter(
    summary: DataSummary,
    lang: str,
    client: OpenRouterClient | None,
    currency: str = "EUR",
    margin_pct: float | None = None,
) -> tuple[DataInterpretation, dict]:
    """Draft the phase-1 form from the database. Returns the draft and a trace event.

    The model only sees aggregated metrics and price options computed in
    Python; it picks one option (or none) and writes the text fields. Values
    the founder stored in the ``business`` table always win. Raises
    ``LLMError`` if every free model fails (the app then uses the demo rules).
    """
    options = estimates.price_options(summary, margin_pct)
    if client is None:
        result = demo.demo_interpretation(summary, lang, margin_pct)
        event = {"engine": "rule-based demo (no AI)"}
    else:
        messages = prompts.interpreter_messages(summary, options, currency, lang)
        result, info = client.complete_json(messages, DataInterpretation)
        event = {"engine": "openrouter", "prompt": messages, "call": info.to_dict()}
    result = _clean_interpretation(result, summary, options, lang)
    event.update(price_options=options, output=result)
    return result, event


def _clean_interpretation(
    result: DataInterpretation, summary: DataSummary, options: list[estimates.PriceOption], lang: str
) -> DataInterpretation:
    """Keep the draft consistent with the data: exact segment names, a real option, founder facts first."""
    by_name = {s.segment.strip().lower(): s.description for s in result.segments}
    segs = []
    for i, stats in enumerate(summary.segments):
        desc = by_name.get(stats.name.strip().lower())
        if desc is None and i < len(result.segments):
            desc = result.segments[i].description
        segs.append(SegmentDescription(segment=stats.name, description=desc or demo.describe_segment(stats, summary, lang)))

    pct, change = None, None
    if result.chosen_change_pct is not None and options:
        nearest = min(options, key=lambda o: abs(o.change_pct - result.chosen_change_pct))
        if abs(nearest.change_pct - result.chosen_change_pct) <= 2.5:
            pct = nearest.change_pct
            change = "increase" if pct > 0 else "decrease"
            if result.change_type == "restructure":
                change = "restructure"

    biz = summary.business
    warnings = demo.data_warnings(summary, lang) + [w for w in result.data_warnings if w]
    return result.model_copy(update={
        "service_name": (biz.service_name if biz and biz.service_name else result.service_name),
        "value_proposition": (biz.value_proposition if biz and biz.value_proposition else result.value_proposition),
        "chosen_change_pct": pct,
        "change_type": change,
        "segments": segs,
        "data_warnings": list(dict.fromkeys(warnings))[:6],
    })


def option_for(result: DataInterpretation, options: list[estimates.PriceOption]) -> estimates.PriceOption | None:
    return next((o for o in options if o.change_pct == result.chosen_change_pct), None)


def run_analyst(
    data: BusinessInput,
    lang: str,
    trace: Trace,
    client: OpenRouterClient | None,
    summary: DataSummary | None = None,
    interpreter_event: dict | None = None,
    schema_event: dict | None = None,
) -> AnalysisResult:
    trace.log("input", business=data)
    if summary is not None:
        trace.log("database", source=summary.source, synthetic=summary.synthetic, metrics=summary)
    if schema_event is not None:
        trace.log("schema", **schema_event)
    if interpreter_event is not None:
        trace.log("interpreter", **interpreter_event)
    if client is None:
        result = demo.demo_analysis(data, lang, summary)
        trace.log("analyst", engine="rule-based demo (no AI)", output=result)
        return result
    messages = prompts.analyst_messages(data, lang, summary)
    result, info = client.complete_json(messages, AnalysisResult)
    result = _align_segments(data, result)
    trace.log("analyst", engine="openrouter", prompt=messages, output=result, call=info.to_dict())
    return result


def _align_segments(data: BusinessInput, result: AnalysisResult) -> AnalysisResult:
    """Map the model's segments back to the founder's names, in the founder's order.

    Free models sometimes rename, reorder or drop a segment. Missing ones get a
    wide, low-confidence placeholder so the human must set them explicitly.
    """
    by_name = {s.segment.strip().lower(): s for s in result.segments}
    aligned = []
    for i, seg in enumerate(data.segments):
        match = by_name.get(seg.name.strip().lower())
        if match is None and i < len(result.segments):
            match = result.segments[i]
        if match is None:
            match = SegmentAnalysis(
                segment=seg.name,
                likely_reaction="—",
                objections=["(the model did not analyse this segment)"],
                reasoning="No analysis returned for this segment; set retention manually.",
                retention_low=50,
                retention_high=100,
                confidence="low",
            )
        aligned.append(match.model_copy(update={"segment": seg.name}))
    return result.model_copy(update={"segments": aligned})


def run_finance(
    data: BusinessInput, decision: HumanDecision, trace: Trace
) -> tuple[dict[str, finance.ScenarioResult], dict]:
    results = finance.compute_all(data, decision)
    verdict = finance.verdict(data, decision, results)
    trace.log("finance", engine="python (deterministic)", scenarios=results, verdict=verdict)
    return results, verdict


def run_strategist(
    data: BusinessInput,
    decision: HumanDecision,
    results: dict[str, finance.ScenarioResult],
    lang: str,
    trace: Trace,
    client: OpenRouterClient | None,
) -> StrategyResult:
    if client is None:
        result = demo.demo_strategy(data, decision, lang)
        trace.log("strategist", engine="rule-based demo (no AI)", output=result)
        return result
    messages = prompts.strategist_messages(data, decision, _scenario_summary(results, data.currency), lang)
    result, info = client.complete_json(messages, StrategyResult)
    trace.log("strategist", engine="openrouter", prompt=messages, output=result, call=info.to_dict())
    return result


__all__ = ["run_schema_reader", "run_interpreter", "option_for", "run_analyst", "run_finance", "run_strategist", "CallInfo"]
