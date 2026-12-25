"""Async clients per backend, plus normalization of their raw responses.

A client takes the exact request body (from models.build_request) and returns
the raw response JSON as a dict. ``normalize`` maps a raw response to the
fields every row carries, whatever the backend.
"""

from __future__ import annotations

import inspect
import os
from typing import Any, Protocol

import anthropic
from openai import AsyncOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
# OpenAI-compatible base; the SDK appends /chat/completions. Override with
# INFOMANIAK_BASE_URL if Infomaniak changes the path.
INFOMANIAK_BASE_URL = "https://api.infomaniak.com/2/ai/{product_id}/openai/v1"


class Completer(Protocol):
    async def __call__(self, request: dict[str, Any]) -> dict[str, Any]: ...


class AnthropicClient:
    """Claude via the official anthropic SDK. Credentials resolve from the
    environment: ANTHROPIC_API_KEY, or an `ant auth login` profile."""

    def __init__(self, *, timeout: float = 600.0, max_retries: int = 5) -> None:
        self._client = anthropic.AsyncAnthropic(timeout=timeout, max_retries=max_retries)
        self._kwargs = set(inspect.signature(self._client.messages.create).parameters) - {
            "extra_headers", "extra_query", "extra_body", "timeout", "stream",
        }

    @property
    def api_version(self) -> str | None:
        return self._client.default_headers.get("anthropic-version")

    async def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        kwargs = {k: v for k, v in request.items() if k in self._kwargs}
        extra = {k: v for k, v in request.items() if k not in self._kwargs}
        msg = await self._client.messages.create(**kwargs, extra_body=extra or None)
        raw = msg.to_dict()
        raw["_request_id"] = msg._request_id
        raw["_api_version"] = self.api_version
        return raw

    async def aclose(self) -> None:
        await self._client.close()


class OpenRouterClient:
    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = OPENROUTER_BASE_URL,
        timeout: float = 600.0,
        max_retries: int = 5,
    ) -> None:
        key = api_key or os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise RuntimeError("OPENROUTER_API_KEY is not set")
        self._client = AsyncOpenAI(
            api_key=key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,  # SDK retries 408/409/429/5xx with backoff
            default_headers={"X-Title": "swiss-vote"},
        )

    async def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        body = dict(request)
        model, messages = body.pop("model"), body.pop("messages")
        resp = await self._client.chat.completions.create(
            model=model, messages=messages, extra_body=body
        )
        return resp.model_dump(mode="json")

    async def aclose(self) -> None:
        await self._client.close()


class InfomaniakClient(OpenRouterClient):
    """Infomaniak AI Services via its OpenAI-compatible endpoint.

    Needs INFOMANIAK_API_TOKEN and either INFOMANIAK_BASE_URL or
    INFOMANIAK_PRODUCT_ID (both account-specific, so kept out of the repo in
    ~/.swiss_vote/infomaniak.env).
    """

    def __init__(self, *, timeout: float = 600.0, max_retries: int = 5) -> None:
        key = os.environ.get("INFOMANIAK_API_TOKEN")
        if not key:
            raise RuntimeError("INFOMANIAK_API_TOKEN is not set")
        base_url = os.environ.get("INFOMANIAK_BASE_URL")
        if not base_url:
            product = os.environ.get("INFOMANIAK_PRODUCT_ID")
            if not product:
                raise RuntimeError("set INFOMANIAK_BASE_URL or INFOMANIAK_PRODUCT_ID")
            base_url = INFOMANIAK_BASE_URL.format(product_id=product)
        super().__init__(key, base_url=base_url, timeout=timeout, max_retries=max_retries)


def make_client(backend: str) -> Any:
    return {
        "anthropic": AnthropicClient,
        "openrouter": OpenRouterClient,
        "infomaniak": InfomaniakClient,
    }[backend]()


def normalize(backend: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Map a raw response to: text, reasoning_text, finish_reason,
    response_model, provider, generation_id, usage, api_version, error."""
    if backend == "anthropic":
        return _normalize_anthropic(raw)
    n = _normalize_openrouter(raw)
    if backend == "infomaniak":
        n["provider"] = n.get("provider") or "infomaniak"
    return n


def _normalize_anthropic(raw: dict[str, Any]) -> dict[str, Any]:
    if raw.get("type") == "error":
        return {"error": raw.get("error") or "error response"}
    blocks = raw.get("content") or []
    texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
    thinking = [b.get("thinking", "") for b in blocks if b.get("type") == "thinking"]
    return {
        "text": "".join(texts) if texts else None,
        "reasoning_text": "\n\n".join(t for t in thinking if t) or None,
        "finish_reason": raw.get("stop_reason"),
        "response_model": raw.get("model"),
        "provider": "anthropic",
        "generation_id": raw.get("_request_id") or raw.get("id"),
        "usage": raw.get("usage"),
        "api_version": raw.get("_api_version"),
        "error": None,
    }


def _content_text(content: Any) -> str | None:
    if content is None or isinstance(content, str):
        return content
    if isinstance(content, list):  # content parts
        return "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content)


def _normalize_openrouter(raw: dict[str, Any]) -> dict[str, Any]:
    choices = raw.get("choices") or []
    base = {
        "response_model": raw.get("model"),
        "provider": raw.get("provider"),
        "generation_id": raw.get("id"),
        "usage": raw.get("usage"),
        "api_version": None,
    }
    if raw.get("error") or not choices:
        return {**base, "error": raw.get("error") or "response has no choices"}
    choice = choices[0]
    msg = choice.get("message") or {}
    return {
        **base,
        "text": _content_text(msg.get("content")),
        "reasoning_text": msg.get("reasoning"),
        "finish_reason": choice.get("finish_reason"),
        "error": None,
    }
