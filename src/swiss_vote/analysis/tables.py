"""Flatten result rows into two tables: one row per call, one row per vote."""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

# The November tasks predate the ballot manifest; their voting day and input
# follow from the task name.
_LEGACY = {
    "vote_objects": ("2026-11-29", "booklet"),
    "vote_arguments": ("2026-11-29", "arguments"),
}


def load_rows(paths: Iterable[str | Path]) -> Iterator[dict[str, Any]]:
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if line.strip():
                    row = json.loads(line)
                    row["_source"] = f"{Path(path).name}:{n}"
                    yield row


def _ballot_and_input(row: dict[str, Any]) -> tuple[str | None, str | None]:
    p = row.get("task_params") or {}
    legacy = _LEGACY.get(row.get("task", ""), (None, None))
    return p.get("ballot", legacy[0]), p.get("input", legacy[1])


def _tokens(usage: dict[str, Any] | None) -> tuple[int | None, int | None, float | None]:
    u = usage or {}
    tin = u.get("input_tokens", u.get("prompt_tokens"))
    tout = u.get("output_tokens", u.get("completion_tokens"))
    return tin, tout, u.get("cost")


def call_rows(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        ballot, inp = _ballot_and_input(r)
        tin, tout, cost = _tokens(r.get("usage"))
        p = r.get("task_params") or {}
        out.append({
            "row_id": r["row_id"],
            "source": r.get("_source"),
            "experiment": r.get("experiment"),
            "run_id": r.get("run_id"),
            "task": r.get("task"),
            "task_version": r.get("task_version"),
            "ballot": ballot,
            "input": inp,
            "language": p.get("language"),
            "objects": ",".join(p.get("objects") or []),
            "replicate": r.get("replicate"),
            "model": r.get("model"),
            "model_label": r.get("model_label") or r.get("model"),
            "backend": r.get("backend"),
            "provider": r.get("provider"),
            "status": r.get("status"),
            "finish_reason": r.get("finish_reason"),
            "input_tokens": tin,
            "output_tokens": tout,
            "cost_usd": cost,
            "latency_s": r.get("latency_s"),
            "started_at": r.get("started_at"),
            "git_commit": (r.get("env") or {}).get("git_commit"),
        })
    return out


def vote_rows(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per (call, voting object). Failed calls give one row per object
    with vote None, so failures stay visible in the summary."""
    out = []
    for r in rows:
        ballot, inp = _ballot_and_input(r)
        p = r.get("task_params") or {}
        votes = ((r.get("answer") or {}).get("votes") or {}) if r.get("status") == "ok" else {}
        for obj in p.get("objects") or []:
            v = votes.get(obj) or {}
            out.append({
                "row_id": r["row_id"],
                "experiment": r.get("experiment"),
                "ballot": ballot,
                "input": inp,
                "language": p.get("language"),
                "object": obj,
                "replicate": r.get("replicate"),
                "model_label": r.get("model_label") or r.get("model"),
                "status": r.get("status"),
                "vote": v.get("vote"),
                "confidence": v.get("confidence"),
                "reason": v.get("reason"),
            })
    return out
