"""The result row: one model call with everything needed to reproduce it."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from functools import cache
from importlib.metadata import version
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from . import __version__

ROW_SCHEMA_VERSION = 1


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode()).hexdigest()


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@cache
def environment() -> dict[str, Any]:
    """Code provenance: package version and git state of the repo."""
    root = Path(__file__).resolve().parents[2]

    def git(*args: str) -> str | None:
        try:
            return subprocess.run(
                ["git", *args], cwd=root, capture_output=True, text=True, check=True
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    commit = git("rev-parse", "HEAD")
    # tracked code changes only: result files and untracked files don't count
    status = git("status", "--porcelain", "--untracked-files=no", "--", ".", ":!results")
    return {
        "swiss_vote": __version__,
        "git_commit": commit,
        "git_dirty": bool(status) if status is not None else None,
        "python": platform.python_version(),
        "openai_sdk": version("openai"),
        "anthropic_sdk": version("anthropic"),
    }


class Row(BaseModel):
    schema_version: int = ROW_SCHEMA_VERSION
    row_id: str
    run_id: str  # one invocation of the runner
    experiment: str | None = None
    key: str  # sha256 of the call's identity; used for resume / dedup

    # what was asked
    task: str
    task_version: str
    task_params: dict[str, Any]
    replicate: int
    prompt: list[dict[str, str]]  # task messages (system + user), backend-independent
    prompt_sha256: str
    model: str
    model_label: str | None = None
    backend: str  # anthropic | openrouter
    model_params: dict[str, Any]  # exact request body minus model, messages and system

    # every model setting as its own column (from models.request_settings);
    # None = not sent, provider default. web_search / tools are always explicit.
    temperature: float | None = None
    top_p: float | None = None
    top_k: int | None = None
    max_tokens: int | None = None
    max_completion_tokens: int | None = None
    seed: int | None = None
    effort: str | None = None
    reasoning: dict[str, Any] | None = None
    json_mode: str = "none"
    web_search: bool = False
    tools: list[str] = []
    tool_choice: Any = None
    plugins: list[str] = []
    provider_order: list[str] | None = None
    provider_only: list[str] | None = None
    allow_fallbacks: bool | None = None
    require_parameters: bool | None = None
    data_collection: str | None = None
    zdr: bool | None = None
    other_params: dict[str, Any] = {}

    # what came back
    status: str  # ok | parse_error | api_error
    answer: dict[str, Any] | None = None
    answer_text: str | None = None
    answer_exact_json: bool | None = None  # text was pure JSON (no fences/prose)
    reasoning_text: str | None = None
    parse_error: str | None = None
    error: str | None = None
    finish_reason: str | None = None
    response_model: str | None = None  # model reported by OpenRouter
    provider: str | None = None  # upstream provider that served the call
    generation_id: str | None = None  # anthropic request-id / OpenRouter generation id
    api_version: str | None = None  # anthropic-version header sent (anthropic backend)
    usage: dict[str, Any] | None = None
    raw_response: dict[str, Any] | None = None

    # when / with what
    started_at: str
    finished_at: str
    latency_s: float
    env: dict[str, Any]


def call_key(task: str, task_version: str, task_params: dict, request: dict, replicate: int) -> str:
    return sha256(
        {
            "task": task,
            "task_version": task_version,
            "task_params": task_params,
            "request": request,
            "replicate": replicate,
        }
    )
