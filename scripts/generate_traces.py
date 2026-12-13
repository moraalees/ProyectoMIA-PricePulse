"""Generate example traces for the three fictional businesses.

Usage:
    python scripts/generate_traces.py            # demo mode (rule-based, no AI, no key)
    python scripts/generate_traces.py --live     # real OpenRouter :free models (needs OPENROUTER_API_KEY)
    python scripts/generate_traces.py --live --lang en

Each example loads its synthetic customer database (data/*.db), so the
analyst works from real-looking metrics. The human checkpoint is scripted here
(it is marked as ``scripted_human`` in each trace): the script accepts the
proposed objective and new customers, lowers one retention estimate and drops
one objection, to show that the founder's edits, not the AI's, drive the
numbers. Real runs from the app record the founder's actual edits instead.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from pricepulse import agents, demo, estimates  # noqa: E402
from pricepulse.llm import OpenRouterClient  # noqa: E402
from pricepulse.pdf_report import build_pdf  # noqa: E402
from pricepulse.report import build_report  # noqa: E402
from pricepulse.schemas import HumanDecision, SegmentDecision  # noqa: E402
from pricepulse.trace import Trace  # noqa: E402



def scripted_human(analysis, data, objective, acquisition) -> HumanDecision:
    segments = []
    for i, a in enumerate(analysis.segments):
        low, high = round(a.retention_low), round(a.retention_high)
        expected = round((low + high) / 2)
        kept = list(a.objections)
        if i == 0:
            # The founder is more cautious than the AI on the first segment
            # and discards one objection that does not apply to the business.
            expected = max(low, expected - 3)
            kept = kept[:-1] if len(kept) > 1 else kept
        seg = next(s for s in data.segments if s.name == a.segment)
        segments.append(
            SegmentDecision(
                segment=a.segment, share_pct=seg.share_pct,
                pessimistic=low, expected=expected, optimistic=high, kept_objections=kept,
            )
        )
    return HumanDecision(
        segments=segments, objective=objective, acquisition_pct=acquisition,
        founder_notes="Scripted checkpoint for the example trace.", edited_vs_ai=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="use OpenRouter :free models")
    parser.add_argument("--lang", default="es", choices=["es", "en"])
    parser.add_argument("--out", default=str(ROOT / "docs" / "traces"))
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    client = None
    if args.live:
        key = os.getenv("OPENROUTER_API_KEY")
        if not key:
            sys.exit("OPENROUTER_API_KEY is not set (see .env.example).")
        models = os.getenv("OPENROUTER_MODELS")
        client = OpenRouterClient(key, models.split(",") if models else None)

    mode = "live" if client else "demo"
    for key in demo.EXAMPLES:
        data = demo.example_input(key, args.lang)
        summary = demo.example_summary(key, args.lang)
        trace = Trace(mode=mode, lang=args.lang, models=client.models if client else [])
        analysis = agents.run_analyst(data, args.lang, trace, client, summary)
        proposal = estimates.propose(data, analysis, summary)
        trace.log("proposal", engine="python (deterministic)", proposal=proposal)
        decision = scripted_human(analysis, data, proposal.objective, proposal.acquisition_pct)
        trace.log("human_checkpoint", decision=decision, scripted_human=True)
        results, verdict = agents.run_finance(data, decision, trace)
        strategy = agents.run_strategist(data, decision, results, args.lang, trace, client)
        name = f"{mode}_{args.lang}_{key}"
        path = trace.save(args.out, name)
        report = build_report(data, analysis, decision, results, strategy, args.lang, mode, trace.run_id)
        (Path(args.out) / f"{name}.md").write_text(report, encoding="utf-8")
        pdf = build_pdf(data, analysis, decision, results, strategy, args.lang, mode, trace.run_id, summary)
        (Path(args.out) / f"{name}.pdf").write_bytes(pdf)
        e = results["expected"]
        print(
            f"{name}: expected MRR {e.mrr_before:,.0f} -> {e.mrr_after:,.0f} {data.currency} "
            f"({e.mrr_delta_pct:+.1f}%), lost {e.customers_lost:.0f} · {trace.summary()} · {path.name}"
        )


if __name__ == "__main__":
    main()
