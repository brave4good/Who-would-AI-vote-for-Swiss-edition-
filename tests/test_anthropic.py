import asyncio
import json

import anthropic
import httpx2 as httpx
import pytest

from swiss_vote.client import AnthropicClient, normalize
from swiss_vote.experiment import Experiment
from swiss_vote.models import ModelConfig, build_request
from swiss_vote.runner import run
from swiss_vote.task import get_task

PARAMS = {"question": "Q?", "options": ["a", "b"], "system_prompt": "Be brief."}


def anthropic_raw(text, **kw):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": [{"type": "thinking", "thinking": "", "signature": "s"},
                    {"type": "text", "text": text}],
        "stop_reason": "end_turn", "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 7},
        "_request_id": "req_1", "_api_version": "2026-10-21", **kw,
    }


def test_backend_inferred_from_model_id():
    assert ModelConfig(model="claude-opus-5-5").resolved_backend == "anthropic"
    assert ModelConfig(model="google/gemini-x").resolved_backend == "openrouter"
    assert ModelConfig(model="anthropic/claude-x", backend="openrouter").resolved_backend == "openrouter"


def test_anthropic_request_shape():
    t = get_task("demo_choice")
    p = t.validate(PARAMS)
    req = build_request(t, p, ModelConfig(model="claude-opus-5-5", max_tokens=1000,
                                          effort="high", json_mode="schema"))
    assert req["system"] == "Be brief."
    assert [m["role"] for m in req["messages"]] == ["user"]
    assert req["output_config"]["effort"] == "high"
    assert req["output_config"]["format"]["type"] == "json_schema"
    assert "usage" not in req and "provider" not in req


@pytest.mark.parametrize("bad", [{"temperature": 0}, {"top_p": 1}, {"seed": 1},
                                 {"provider": {"order": ["x"]}}, {"json_mode": "object"},
                                 {"max_tokens": None}])
def test_anthropic_rejects_unsupported(bad):
    t = get_task("demo_choice")
    cfg = ModelConfig(**{"model": "claude-opus-5-5", "max_tokens": 1000, **bad})
    with pytest.raises(ValueError):
        build_request(t, t.validate(PARAMS), cfg)


def test_normalize_anthropic():
    n = normalize("anthropic", anthropic_raw('{"choice": "a"}'))
    assert n["text"] == '{"choice": "a"}' and n["reasoning_text"] is None
    assert n["finish_reason"] == "end_turn" and n["provider"] == "anthropic"
    assert n["generation_id"] == "req_1" and n["api_version"] == "2026-10-21"
    refusal = normalize("anthropic", {**anthropic_raw("x"), "content": [], "stop_reason": "refusal"})
    assert refusal["text"] is None and refusal["finish_reason"] == "refusal"


def test_mixed_backends_rows(tmp_path):
    exp = Experiment.model_validate({
        "name": "t", "task": "demo_choice", "params": PARAMS,
        "model_defaults": {"max_tokens": 500},
        "models": [{"model": "claude-opus-5-5", "effort": "high"}, {"model": "x/other"}],
    })

    async def claude(req):
        return anthropic_raw('{"choice": "b", "confidence": 0.9}')

    async def router(req):
        return {"id": "gen", "model": "x/other", "provider": "P",
                "choices": [{"message": {"content": '{"choice": "a", "confidence": 1}'},
                             "finish_reason": "stop"}], "usage": {}}

    rows = {r.backend: r for r in asyncio.run(
        run(exp.jobs(), tmp_path / "r.jsonl", {"anthropic": claude, "openrouter": router}))}
    c, o = rows["anthropic"], rows["openrouter"]
    assert c.status == "ok" and c.answer["choice"] == "b"
    assert c.effort == "high" and c.temperature is None and c.web_search is False and c.tools == []
    assert c.api_version == "2026-10-21" and c.usage["output_tokens"] == 7
    assert c.prompt == o.prompt and c.prompt_sha256 == o.prompt_sha256  # backend-independent
    assert "system" not in c.model_params and c.model_params["output_config"] == {"effort": "high"}
    assert c.env["anthropic_sdk"]


def test_anthropic_client_sends_exact_body(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["version"] = request.headers.get("anthropic-version")
        seen["body"] = json.loads(request.content)
        raw = anthropic_raw('{"choice": "a"}')
        raw.pop("_request_id"), raw.pop("_api_version")
        return httpx.Response(200, json=raw, headers={"request-id": "req_xyz"})

    c = AnthropicClient()
    c._client = anthropic.AsyncAnthropic(
        api_key="k", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    req = {"model": "claude-opus-5-5", "max_tokens": 100, "system": "s",
           "messages": [{"role": "user", "content": "hi"}],
           "output_config": {"effort": "high"}, "some_new_param": True}
    raw = asyncio.run(c(req))
    assert seen["url"].endswith("/v1/messages")
    assert seen["body"] == req  # unknown params go through extra_body unchanged
    assert seen["version"] == "2026-10-21" == raw["_api_version"]
    assert raw["_request_id"] == "req_xyz"
