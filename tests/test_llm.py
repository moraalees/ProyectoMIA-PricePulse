"""LLM client checks with a fake network (no API key, no cost)."""

import json

import httpx
import pytest

from pricepulse.llm import LLMError, OpenRouterClient, PaidModelError, ensure_free, extract_json
from pricepulse.schemas import AnalysisResult

GOOD = {
    "segments": [
        {
            "segment": "A",
            "likely_reaction": "They accept it.",
            "objections": ["Too expensive"],
            "reasoning": "Because the price rises 20% and they use it daily.",
            "evidence_from_input": ["+20%"],
            "retention_low": 90,
            "retention_high": 80,  # reversed on purpose: the schema must reorder it
            "confidence": "medium",
        }
    ],
    "assumptions_to_verify": ["Competitor prices"],
    "overall_risk": "Low",
}


def test_extract_json_variants():
    raw = json.dumps(GOOD)
    assert extract_json(raw)["overall_risk"] == "Low"
    assert extract_json(f"```json\n{raw}\n```")["overall_risk"] == "Low"
    assert extract_json(f"Sure! Here it is:\n{raw}\nHope it helps {{:)}}")["overall_risk"] == "Low"
    with pytest.raises(ValueError):
        extract_json("no json here")
    with pytest.raises(ValueError):
        extract_json("")


def test_only_free_models_allowed():
    assert ensure_free(["a/b:free", " c/d:free "]) == ["a/b:free", "c/d:free"]
    with pytest.raises(PaidModelError):
        ensure_free(["openai/gpt-5"])
    with pytest.raises(PaidModelError):
        OpenRouterClient("key", ["a/b:free", "paid/model"])


def _answer(content: str, model: str = "m1:free") -> dict:
    return {
        "model": model,
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 50},
    }


def test_retry_on_invalid_json_then_success(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda *_: None)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body["model"])
        assert request.headers["Authorization"] == "Bearer test-key"
        if len(calls) == 1:
            return httpx.Response(200, json=_answer("not json at all"))
        return httpx.Response(200, json=_answer(json.dumps(GOOD)))

    client = OpenRouterClient("test-key", ["m1:free"], transport=httpx.MockTransport(handler))
    result, info = client.complete_json([{"role": "user", "content": "x"}], AnalysisResult)
    assert result.segments[0].retention_low == 80  # reordered by the schema
    assert info.prompt_tokens == 100
    assert len(info.attempts) == 2
    assert info.attempts[0]["ok"] is False and info.attempts[1]["ok"] is True


def test_fallback_to_next_model_on_rate_limit(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda *_: None)

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        if model == "m1:free":
            return httpx.Response(429, json={"error": "rate limited"})
        return httpx.Response(200, json=_answer(json.dumps(GOOD), model="m2:free"))

    client = OpenRouterClient("k", ["m1:free", "m2:free"], transport=httpx.MockTransport(handler))
    _, info = client.complete_json([{"role": "user", "content": "x"}], AnalysisResult)
    assert info.model == "m2:free"
    # A rate-limited model is skipped at once instead of being retried.
    assert [a["model"] for a in info.attempts] == ["m1:free", "m2:free"]


def test_bad_key_stops_immediately():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid key"})

    client = OpenRouterClient("bad", ["m1:free", "m2:free"], transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError) as exc:
        client.complete_json([{"role": "user", "content": "x"}], AnalysisResult)
    assert len(exc.value.attempts) == 1
    assert "bad" not in str(exc.value)  # the key never appears in errors


def test_all_models_fail(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda *_: None)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_answer('{"segments": []}'))

    client = OpenRouterClient("k", ["m1:free"], transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError):
        client.complete_json([{"role": "user", "content": "x"}], AnalysisResult)


def test_time_budget_gives_up_instead_of_making_the_founder_wait(monkeypatch):
    clock = iter([0.0, 0.0, 30.0, 30.0, 80.0, 80.0, 80.0, 80.0])
    monkeypatch.setattr("time.perf_counter", lambda: next(clock))
    monkeypatch.setattr("time.sleep", lambda *_: None)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "overloaded"})

    client = OpenRouterClient("k", ["m1:free", "m2:free"], budget_s=75, transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError, match="too long") as exc:
        client.complete_json([{"role": "user", "content": "x"}], AnalysisResult)
    assert "budget" in exc.value.attempts[-1]["error"]
