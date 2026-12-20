import asyncio
import json

import httpx2 as httpx
from openai import AsyncOpenAI

from swiss_vote.client import OpenRouterClient


def test_client_sends_exact_body_and_returns_extras():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "id": "gen-9", "object": "chat.completion", "created": 0, "model": "m/x",
            "provider": "Prov",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "{}", "reasoning": "hmm"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2, "cost": 0.5},
        })

    c = OpenRouterClient(api_key="k")
    c._client = AsyncOpenAI(api_key="k", base_url="https://openrouter.ai/api/v1",
                            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    req = {"model": "m/x", "messages": [{"role": "user", "content": "hi"}],
           "temperature": 0, "provider": {"order": ["p"]}, "reasoning": {"effort": "high"},
           "usage": {"include": True}}
    resp = asyncio.run(c(req))
    assert seen["url"].endswith("/chat/completions")
    assert seen["body"] == req
    assert resp["provider"] == "Prov" and resp["usage"]["cost"] == 0.5
    assert resp["choices"][0]["message"]["reasoning"] == "hmm"
