"""Prompts for the LLM agents (data interpreter, analyst, strategist).

Design rules shared by both prompts:
- JSON only, with an explicit schema, so the output can be validated.
- Every claim must point to something the founder wrote (traceable reasoning).
- The model gives *ranges* and *hypotheses*, never final numbers or decisions.
- The model never does revenue arithmetic: Python does.
"""

from __future__ import annotations

import json

from .data import DataSummary
from .estimates import PriceOption, segment_estimate
from .schemas import BusinessInput, HumanDecision

INTERPRETER_SYSTEM = """You help an early-stage founder of a subscription business fill in the form of a \
pricing tool, starting from their customer database. Code has already read the database and computed \
aggregated metrics; you only see those metrics, never customer rows.

Your job is to write a DRAFT the founder will review and edit:
1. "service_name" and "value_proposition": if "business_facts_from_founder" gives them, copy them \
exactly. Otherwise infer a plausible, modest draft from the file name, segment names and metrics \
(e.g. what kind of service these customers seem to pay for). Never claim facts you cannot see; keep \
the value proposition to 1-2 sentences.
2. "segments": one entry per segment, with the exact segment name. "description" says, in 1-2 natural \
sentences (max 300 characters), who these customers seem to be and what they value, citing 2-3 metrics \
(e.g. "low usage (6 a month) and NPS 5.5; 17% left after the last price rise").
3. Price: "price_options" were computed by code from the data. Choose the option you would test, by \
copying its "change_pct" into "chosen_change_pct", or null when the data does not support any option \
(e.g. no past price changes, or every option loses revenue). Prefer options that keep expected \
retention clearly above break-even and are not far beyond past price changes. "change_type" is \
"increase" or "decrease" by the sign of the option, or null with no option. Explain the choice in \
"price_reason" (1-2 sentences) citing the option's numbers. Never invent a price.
4. "change_notes": 1-2 sentences summarising what the data says that matters for pricing.
5. "data_warnings": 0-3 short warnings about the data itself (small segments, short history, missing \
NPS, no past price changes...).
6. Answer ONLY with one JSON object, no markdown fences, matching this schema:
{
  "service_name": "<text>",
  "value_proposition": "<text>",
  "change_type": "increase" | "decrease" | null,
  "chosen_change_pct": <number from price_options> | null,
  "price_reason": "<text>",
  "change_notes": "<text>",
  "segments": [{"segment": "<exact name>", "description": "<text>"}],
  "data_warnings": ["<text>", "..."]
}
Write all text values in {language}, except names copied from the input."""


def interpreter_messages(
    summary: DataSummary, options: list[PriceOption], currency: str, lang: str
) -> list[dict]:
    system = INTERPRETER_SYSTEM.replace("{language}", LANG_NAME.get(lang, "English"))
    biz = summary.business
    payload = {
        "file_name": summary.source,
        "currency": currency,
        "current_monthly_price_median": summary.current_price,
        "business_facts_from_founder": biz.model_dump(exclude_defaults=True) if biz else None,
        "customer_database": summary.for_prompt(),
        "price_options": [o.model_dump() for o in options],
    }
    user = (
        "Draft the form for this customer database.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]

LANG_NAME = {"es": "Spanish (Spain)", "en": "English"}
DATE_PLACEHOLDER = {"es": "[FECHA DE EFECTO]", "en": "[EFFECTIVE DATE]"}

ANALYST_SYSTEM = """You are a pricing analyst who helps early-stage founders of subscription businesses \
think critically before changing prices. You simulate how each customer segment is likely to react.

Rules:
1. Base every reaction on the founder's input. In "evidence_from_input" quote or paraphrase the exact \
facts you used (price change %, value proposition, segment description...). Do not invent market data, \
competitors or statistics that are not in the input.
2. Give retention as a RANGE (retention_low, retention_high), in percent of the segment's current \
customers who would stay after the change. These are heuristic hypotheses, not forecasts. Prefer honest, \
wide ranges when the input is thin, and set "confidence" accordingly.
3. Objections must be concrete, phrased like the customer would say them, max 4 per segment.
4. In "assumptions_to_verify" list 2-4 weak points of YOUR OWN analysis that the founder should check \
with real data (e.g. switching costs you could not see, contract terms, competitor prices).
5. Never compute revenue or money totals. Never recommend a final decision.
6. If "customer_database" is present, it holds REAL metrics computed by code from the founder's \
customer history (churn, tenure, NPS, annual contracts, failed payments, reaction to past price changes) \
and a "data_based_retention_estimate" per segment. Anchor each range on that estimate and cite the \
metrics you used in "evidence_from_input" (e.g. "monthly churn 4.4%"). Move away from the estimate only \
with a reason stated in "reasoning". Raise confidence only when the data supports it.
7. Answer ONLY with one JSON object, no markdown fences, matching this schema:
{
  "segments": [
    {
      "segment": "<exact segment name from the input>",
      "likely_reaction": "<1-2 sentences>",
      "objections": ["<objection>", "..."],
      "reasoning": "<why, 2-4 sentences, referring to the input>",
      "evidence_from_input": ["<fact from input>", "..."],
      "retention_low": <number 0-100>,
      "retention_high": <number 0-100>,
      "confidence": "low" | "medium" | "high"
    }
  ],
  "assumptions_to_verify": ["<assumption>", "..."],
  "overall_risk": "<1-2 sentences>"
}
Write all text values in {language}."""


STRATEGIST_SYSTEM = """You are a customer communication strategist for an early-stage subscription \
business. The founder has ALREADY reviewed the analysis, approved the retention assumptions and seen the \
financial scenarios computed by deterministic code. Your job is to draft, not to decide.

Rules:
1. Use only the numbers given to you. Do not recompute or invent figures.
2. For each segment, write one key message and a short, honest response to each objection the founder kept. \
No manipulative tactics, no fake urgency, no false scarcity.
3. Draft one announcement email for all customers: clear subject, the change, the effective date \
placeholder {date_placeholder}, why it happens (based on the value proposition), what customers can do, \
and a contact line. Max 220 words. Leave placeholders in square brackets for anything you do not know.
4. Add 3-5 practical rollout tips aligned with the founder's objective.
5. Answer ONLY with one JSON object, no markdown fences, matching this schema:
{
  "segment_messaging": [
    {
      "segment": "<segment name>",
      "key_message": "<1-2 sentences>",
      "objection_responses": [{"objection": "<objection>", "response": "<response>"}]
    }
  ],
  "email_subject": "<subject>",
  "email_body": "<email text, use \\n for new lines>",
  "rollout_tips": ["<tip>", "..."]
}
Write all text values in {language}."""


def _business_block(data: BusinessInput) -> dict:
    return {
        "service_name": data.service_name,
        "value_proposition": data.value_proposition,
        "change_type": data.change_type,
        "currency": data.currency,
        "current_monthly_price": data.current_price,
        "new_monthly_price": data.new_price,
        "price_change_pct": round(data.price_change_pct, 1),
        "active_customers": data.active_customers,
        "gross_margin_pct": data.gross_margin_pct,
        "extra_context_from_founder": data.change_notes or None,
        "segments": [
            {"name": s.name, "share_of_customers_pct": s.share_pct, "description": s.description}
            for s in data.segments
        ],
    }


def _database_block(data: BusinessInput, summary: DataSummary) -> dict:
    block = summary.for_prompt()
    for seg in block["segments"]:
        stats = summary.segment(seg["name"])
        est = segment_estimate(stats, data.price_change_pct)
        seg["data_based_retention_estimate"] = {
            "low": est.low, "expected": est.expected, "high": est.high,
            "confidence": est.confidence,
            "would_leave_anyway_in_60_days_pct": est.baseline_churn_pct,
            "extra_churn_from_price_pct": est.price_churn_pct,
        }
    return block


def analyst_messages(data: BusinessInput, lang: str, summary: DataSummary | None = None) -> list[dict]:
    system = ANALYST_SYSTEM.replace("{language}", LANG_NAME.get(lang, "English"))
    payload = _business_block(data)
    if summary is not None:
        payload["customer_database"] = _database_block(data, summary)
    user = (
        "Analyse this planned price change, segment by segment.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


OBJECTIVE_TEXT = {
    "minimize_churn": "minimize the loss of current customers",
    "maximize_margin": "maximize net margin / revenue",
}


def strategist_messages(
    data: BusinessInput,
    decision: HumanDecision,
    scenario_summary: dict,
    lang: str,
) -> list[dict]:
    system = STRATEGIST_SYSTEM.replace("{language}", LANG_NAME.get(lang, "English")).replace(
        "{date_placeholder}", DATE_PLACEHOLDER.get(lang, DATE_PLACEHOLDER["en"])
    )
    payload = {
        "business": _business_block(data),
        "founder_objective": OBJECTIVE_TEXT[decision.objective],
        "founder_notes": decision.founder_notes or None,
        "approved_segments": [
            {
                "segment": s.segment,
                "expected_retention_pct": s.expected,
                "objections_kept_by_founder": s.kept_objections,
            }
            for s in decision.segments
        ],
        "financial_scenarios_computed_by_code": scenario_summary,
    }
    user = (
        "Draft the communication plan for this approved price change.\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
