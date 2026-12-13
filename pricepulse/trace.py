"""Run traces: a complete, downloadable record of one session.

A trace stores what the founder typed, what each agent was asked and answered
(model, tokens, latency, retries), what the human changed at the checkpoint,
and the deterministic results. It is how the team proves each run in the
documentation, and how a founder can audit a decision later.

API keys are never written to a trace.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _plain(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


class Trace:
    def __init__(self, mode: str, lang: str, models: list[str] | None = None):
        self.data: dict[str, Any] = {
            "run_id": uuid.uuid4().hex[:12],
            "app": "PricePulse AI",
            "started_at": _now(),
            "mode": mode,  # "live" (OpenRouter :free) or "demo" (rule-based, no AI)
            "language": lang,
            "models_configured": models or [],
            "events": [],
        }

    @property
    def run_id(self) -> str:
        return self.data["run_id"]

    def log(self, step: str, **payload: Any) -> None:
        self.data["events"].append({"at": _now(), "step": step, **_plain(payload)})

    def summary(self) -> dict:
        llm_events = [e for e in self.data["events"] if e.get("call")]
        tokens = [e["call"].get("total_tokens") for e in llm_events if e["call"].get("total_tokens")]
        return {
            "llm_calls": len(llm_events),
            "total_tokens": sum(tokens) if tokens else None,
            "human_checkpoint_passed": any(e["step"] == "human_checkpoint" for e in self.data["events"]),
        }

    def to_json(self) -> str:
        out = dict(self.data)
        out["summary"] = self.summary()
        return json.dumps(out, ensure_ascii=False, indent=2)

    def save(self, folder: str | Path, name: str | None = None) -> Path:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name or self.run_id}.json"
        path.write_text(self.to_json(), encoding="utf-8")
        return path
