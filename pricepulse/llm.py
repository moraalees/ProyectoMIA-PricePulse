"""OpenRouter client restricted to free (``:free``) models.

Reliability features:
- Refuses any model id that does not end in ``:free`` (Equal Access AI Policy).
- Timeout, retries with backoff, and fallback to the next free model.
- Strict JSON extraction + Pydantic validation; invalid output triggers a retry
  with the validation error fed back to the model.
- Returns call metadata (model, tokens, latency, attempts) for the trace.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Checked against https://openrouter.ai/api/v1/models on 2026-12-13.
# Free models come and go: override with OPENROUTER_MODELS (comma-separated).
DEFAULT_MODELS = [
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "meta/muse-ember-1.1:free",
]

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """All free models failed. ``attempts`` explains why, for the UI and the trace."""

    def __init__(self, message: str, attempts: list[dict]):
        super().__init__(message)
        self.attempts = attempts


class PaidModelError(ValueError):
    pass


@dataclass
class CallInfo:
    model: str = ""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_s: float = 0.0
    attempts: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": (self.prompt_tokens or 0) + (self.completion_tokens or 0)
            if self.prompt_tokens is not None
            else None,
            "latency_s": round(self.latency_s, 2),
            "attempts": self.attempts,
        }


def ensure_free(models: list[str]) -> list[str]:
    cleaned = [m.strip() for m in models if m and m.strip()]
    paid = [m for m in cleaned if not m.endswith(":free")]
    if paid:
        raise PaidModelError(f"Only ':free' models are allowed, got: {', '.join(paid)}")
    if not cleaned:
        raise PaidModelError("No model configured.")
    return cleaned


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of a model answer.

    Handles code fences, leading prose and trailing comments, which free
    models often add despite instructions.
    """
    if not text or not text.strip():
        raise ValueError("Empty answer from the model.")
    cleaned = _FENCE.sub("", text.strip())
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    if start == -1:
        raise ValueError("No JSON object found in the answer.")
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(cleaned)):
        ch = cleaned[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                value = json.loads(cleaned[start : i + 1])
                if isinstance(value, dict):
                    return value
                break
    raise ValueError("Could not parse a complete JSON object.")


class OpenRouterClient:
    def __init__(
        self,
        api_key: str,
        models: list[str] | None = None,
        *,
        timeout_s: float = 45.0,
        retries_per_model: int = 2,
        budget_s: float = 75.0,
        temperature: float = 0.3,
        transport: httpx.BaseTransport | None = None,
    ):
        if not api_key:
            raise ValueError("An OpenRouter API key is required for live mode.")
        self.api_key = api_key
        self.models = ensure_free(models or DEFAULT_MODELS)
        self.timeout_s = timeout_s
        self.retries_per_model = retries_per_model
        # Total time a founder waits before the app gives up and falls back to demo mode.
        self.budget_s = budget_s
        self.temperature = temperature
        self._transport = transport

    def _post(self, client: httpx.Client, model: str, messages: list[dict]) -> dict:
        resp = client.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "X-Title": "PricePulse AI",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": self.temperature,
                "response_format": {"type": "json_object"},
            },
        )
        if resp.status_code >= 400:
            # Keep the message short: never echo headers (they hold the key).
            detail = resp.text[:300]
            raise httpx.HTTPStatusError(
                f"HTTP {resp.status_code}: {detail}", request=resp.request, response=resp
            )
        return resp.json()

    def complete_json(self, messages: list[dict], schema: type[T]) -> tuple[T, CallInfo]:
        info = CallInfo()
        started = time.perf_counter()
        with httpx.Client(timeout=self.timeout_s, transport=self._transport) as client:
            for model in self.models:
                convo = list(messages)
                for attempt in range(1, self.retries_per_model + 1):
                    remaining = self.budget_s - (time.perf_counter() - started)
                    if remaining < 5:
                        info.latency_s = time.perf_counter() - started
                        info.attempts.append({"model": model, "attempt": attempt, "ok": False,
                                              "error": f"time budget of {self.budget_s:.0f}s used up"})
                        raise LLMError("The free models took too long to answer.", info.attempts)
                    client.timeout = httpx.Timeout(min(self.timeout_s, remaining))
                    record: dict = {"model": model, "attempt": attempt}
                    t0 = time.perf_counter()
                    try:
                        data = self._post(client, model, convo)
                        if "error" in data:
                            raise RuntimeError(str(data["error"])[:300])
                        content = data["choices"][0]["message"].get("content") or ""
                        parsed = schema.model_validate(extract_json(content))
                    except (ValidationError, ValueError) as exc:
                        record.update(ok=False, error=f"invalid output: {str(exc)[:300]}")
                        info.attempts.append(record | {"seconds": round(time.perf_counter() - t0, 2)})
                        # Ask the same model to fix its answer once more.
                        convo = list(messages) + [
                            {
                                "role": "user",
                                "content": "Your previous answer was not valid JSON for the schema "
                                f"({str(exc)[:200]}). Answer again with ONLY the JSON object.",
                            }
                        ]
                        continue
                    except (httpx.HTTPError, KeyError, IndexError, RuntimeError) as exc:
                        record.update(ok=False, error=str(exc)[:300])
                        info.attempts.append(record | {"seconds": round(time.perf_counter() - t0, 2)})
                        status = getattr(getattr(exc, "response", None), "status_code", None)
                        if status in (401, 402, 403):
                            # Bad key or credits issue: other models will fail the same way.
                            info.latency_s = time.perf_counter() - started
                            raise LLMError(str(exc)[:300], info.attempts) from exc
                        if status == 429:
                            break  # rate-limited: this model will not recover in seconds, try the next one
                        if status is None or status >= 500:
                            time.sleep(min(2 * attempt, 6))
                        continue
                    usage = data.get("usage") or {}
                    info.model = data.get("model", model)
                    info.prompt_tokens = usage.get("prompt_tokens")
                    info.completion_tokens = usage.get("completion_tokens")
                    info.latency_s = time.perf_counter() - started
                    info.attempts.append(record | {"ok": True, "seconds": round(time.perf_counter() - t0, 2)})
                    return parsed, info
        info.latency_s = time.perf_counter() - started
        raise LLMError("All free models failed or returned invalid output.", info.attempts)
