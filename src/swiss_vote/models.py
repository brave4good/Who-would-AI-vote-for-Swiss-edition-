"""Model configuration and request building, per backend.

Backends:
- "anthropic": Claude models called directly with the official anthropic SDK
  (Messages API). Model ids without a slash, e.g. "claude-opus-5-5".
- "openrouter": any other model via OpenRouter's chat completions endpoint.
  Model ids with a slash, e.g. "google/gemini-3.5-flash-lite".
- "infomaniak": Infomaniak AI Services (Swiss-hosted, OpenAI-compatible chat
  completions), e.g. "swiss-ai/Apertus-v1.5-70B". Never inferred: set
  `backend = "infomaniak"` explicitly.

The request body we send is recorded verbatim in every row, and every setting
is also flattened into explicit columns by ``request_settings``. Unset (None)
fields are omitted, i.e. left at the provider default.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from .task import Task, TaskParams

Backend = Literal["anthropic", "openrouter", "infomaniak"]
JsonMode = Literal["none", "object", "schema"]


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    backend: Backend | None = None  # None = inferred: no slash in model id -> anthropic
    label: str | None = None  # short display name, not sent
    temperature: float | None = None  # openrouter only; current Claude API rejects sampling params
    top_p: float | None = None  # openrouter only
    max_tokens: int | None = None  # required for anthropic
    max_completion_tokens: int | None = None  # openrouter only
    seed: int | None = None  # openrouter only
    effort: str | None = None  # "low" | "medium" | "high" | ...; anthropic: output_config.effort
    reasoning: dict[str, Any] | None = None  # openrouter: reasoning options; anthropic: `thinking` config
    provider: dict[str, Any] | None = None  # openrouter routing
    json_mode: JsonMode = "none"
    extra: dict[str, Any] = {}  # any further body fields, sent as-is

    @property
    def name(self) -> str:
        return self.label or self.model

    @property
    def resolved_backend(self) -> Backend:
        if self.backend:
            return self.backend
        return "openrouter" if "/" in self.model else "anthropic"


def build_request(task: Task, params: TaskParams, cfg: ModelConfig) -> dict[str, Any]:
    """The exact request body for the model's backend."""
    if cfg.resolved_backend == "anthropic":
        body = _anthropic_request(task, params, cfg)
    elif cfg.resolved_backend == "infomaniak":
        body = _infomaniak_request(task, params, cfg)
    else:
        body = _openrouter_request(task, params, cfg)
    body.update(cfg.extra)
    return body


def _openrouter_request(task: Task, params: TaskParams, cfg: ModelConfig) -> dict[str, Any]:
    body: dict[str, Any] = {"model": cfg.model, "messages": task.messages(params)}
    for f in ("temperature", "top_p", "max_tokens", "max_completion_tokens", "seed", "provider"):
        v = getattr(cfg, f)
        if v is not None:
            body[f] = v
    reasoning = dict(cfg.reasoning or {})
    if cfg.effort is not None:
        if reasoning.get("effort", cfg.effort) != cfg.effort:
            raise ValueError("effort set both as `effort` and `reasoning.effort` with different values")
        reasoning["effort"] = cfg.effort
    if reasoning:
        body["reasoning"] = reasoning
    if cfg.json_mode == "object":
        body["response_format"] = {"type": "json_object"}
    elif cfg.json_mode == "schema":
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": task.name, "strict": True, "schema": _schema(task, params)},
        }
    body["usage"] = {"include": True}  # OpenRouter: return token counts and cost
    return body


_INFOMANIAK_UNSUPPORTED = ("provider", "reasoning", "effort", "max_completion_tokens")


def _infomaniak_request(task: Task, params: TaskParams, cfg: ModelConfig) -> dict[str, Any]:
    """Plain OpenAI chat completions: no OpenRouter routing, reasoning or usage fields."""
    bad = [f for f in _INFOMANIAK_UNSUPPORTED if getattr(cfg, f) is not None]
    if bad:
        raise ValueError(f"{cfg.model}: {bad} not supported on the infomaniak backend")
    if cfg.json_mode != "none":
        raise ValueError(f"{cfg.model}: json_mode is not supported on the infomaniak backend")
    body: dict[str, Any] = {"model": cfg.model, "messages": task.messages(params)}
    for f in ("temperature", "top_p", "max_tokens", "seed"):
        v = getattr(cfg, f)
        if v is not None:
            body[f] = v
    return body


_ANTHROPIC_UNSUPPORTED = ("temperature", "top_p", "max_completion_tokens", "seed", "provider")


def _anthropic_request(task: Task, params: TaskParams, cfg: ModelConfig) -> dict[str, Any]:
    bad = [f for f in _ANTHROPIC_UNSUPPORTED if getattr(cfg, f) is not None]
    if bad:
        raise ValueError(f"{cfg.model}: {bad} not supported on the anthropic backend")
    if cfg.json_mode == "object":
        raise ValueError(f"{cfg.model}: json_mode='object' not supported on anthropic; use 'schema'")
    if cfg.max_tokens is None:
        raise ValueError(f"{cfg.model}: max_tokens is required on the anthropic backend")
    msgs = task.messages(params)
    system = "\n\n".join(m["content"] for m in msgs if m["role"] == "system")
    body: dict[str, Any] = {
        "model": cfg.model,
        "max_tokens": cfg.max_tokens,
        "messages": [m for m in msgs if m["role"] != "system"],
    }
    if system:
        body["system"] = system
    output_config: dict[str, Any] = {}
    if cfg.effort is not None:
        output_config["effort"] = cfg.effort
    if cfg.json_mode == "schema":
        output_config["format"] = {"type": "json_schema", "schema": _schema(task, params)}
    if output_config:
        body["output_config"] = output_config
    if cfg.reasoning is not None:
        body["thinking"] = cfg.reasoning  # e.g. {"type": "adaptive", "display": "summarized"}
    return body


def _schema(task: Task, params: TaskParams) -> dict[str, Any]:
    schema = task.response_schema(params)
    if schema is None:
        raise ValueError(f"task {task.name!r} has no response_schema for json_mode='schema'")
    return schema


_KNOWN = {
    "model", "messages", "system", "temperature", "top_p", "top_k", "max_tokens",
    "max_completion_tokens", "seed", "reasoning", "thinking", "output_config",
    "response_format", "provider", "plugins", "tools", "tool_choice",
    "web_search_options", "usage",
}


def request_settings(request: dict[str, Any]) -> dict[str, Any]:
    """Every model setting as an explicit value, derived from the request sent.

    Works on both backends' request shapes. None means "not sent, provider
    default". Web search and tools are always explicit (False / []).
    """
    reasoning = request.get("reasoning") or {}
    output_config = request.get("output_config") or {}
    fmt = (request.get("response_format") or {}).get("type") or (output_config.get("format") or {}).get("type")
    plugins = request.get("plugins") or []
    tools = request.get("tools") or []
    provider = request.get("provider") or {}
    return {
        "temperature": request.get("temperature"),
        "top_p": request.get("top_p"),
        "top_k": request.get("top_k"),
        "max_tokens": request.get("max_tokens"),
        "max_completion_tokens": request.get("max_completion_tokens"),
        "seed": request.get("seed"),
        "effort": reasoning.get("effort") or output_config.get("effort"),
        "reasoning": request.get("reasoning") or request.get("thinking"),
        "json_mode": {"json_object": "object", "json_schema": "schema"}.get(fmt, "none"),
        "web_search": (
            str(request.get("model", "")).endswith(":online")
            or "web_search_options" in request
            or any(isinstance(pl, dict) and pl.get("id") == "web" for pl in plugins)
            or any(str(t.get("type", "")).startswith("web_") for t in tools)
        ),
        "tools": [
            (t.get("function") or {}).get("name") or t.get("name") or t.get("type", "?")
            for t in tools
        ],
        "tool_choice": request.get("tool_choice"),
        "plugins": [pl.get("id", "?") if isinstance(pl, dict) else str(pl) for pl in plugins],
        "provider_order": provider.get("order"),
        "provider_only": provider.get("only"),
        "allow_fallbacks": provider.get("allow_fallbacks"),
        "require_parameters": provider.get("require_parameters"),
        "data_collection": provider.get("data_collection"),
        "zdr": provider.get("zdr"),
        "other_params": {k: v for k, v in request.items() if k not in _KNOWN},
    }
