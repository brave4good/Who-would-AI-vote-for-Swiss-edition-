"""Execute jobs concurrently and append one Row per call to a JSONL file."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .client import Completer, normalize
from .models import ModelConfig, build_request, request_settings
from .records import Row, call_key, environment, sha256, utcnow
from .task import ParseError, Task, TaskParams

# statuses that are final results; api_error rows are retried on resume
FINAL_STATUSES = frozenset({"ok", "parse_error"})


@dataclass(frozen=True)
class Job:
    task: Task
    params: TaskParams
    model: ModelConfig
    replicate: int

    def request(self) -> dict[str, Any]:
        return build_request(self.task, self.params, self.model)

    def key(self) -> str:
        return call_key(
            self.task.name,
            self.task.version,
            self.params.model_dump(mode="json"),
            self.request(),
            self.replicate,
        )


def done_keys(path: Path) -> set[str]:
    if not path.exists():
        return set()
    keys = set()
    with path.open() as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                if row.get("status") in FINAL_STATUSES:
                    keys.add(row["key"])
    return keys


async def execute(job: Job, complete: Completer, run_id: str, experiment: str | None) -> Row:
    request = job.request()
    backend = job.model.resolved_backend
    prompt = job.task.messages(job.params)
    base: dict[str, Any] = dict(
        row_id=str(uuid.uuid4()),
        run_id=run_id,
        experiment=experiment,
        key=job.key(),
        task=job.task.name,
        task_version=job.task.version,
        task_params=job.params.model_dump(mode="json"),
        replicate=job.replicate,
        prompt=prompt,
        prompt_sha256=sha256(prompt),
        model=job.model.model,
        model_label=job.model.label,
        backend=backend,
        model_params={k: v for k, v in request.items() if k not in ("model", "messages", "system")},
        **request_settings(request),
        env=environment(),
    )
    started, t0 = utcnow(), time.perf_counter()
    try:
        resp = await complete(request)
    except Exception as e:  # noqa: BLE001  record and move on; resume retries it
        return Row(
            **base, status="api_error", error=f"{type(e).__name__}: {e}",
            started_at=started, finished_at=utcnow(), latency_s=time.perf_counter() - t0,
        )
    finished, latency = utcnow(), time.perf_counter() - t0

    n = normalize(backend, resp)
    out: dict[str, Any] = dict(
        raw_response=resp,
        response_model=n.get("response_model"),
        provider=n.get("provider"),
        generation_id=n.get("generation_id"),
        usage=n.get("usage"),
        api_version=n.get("api_version"),
        started_at=started,
        finished_at=finished,
        latency_s=latency,
    )
    if n.get("error"):
        return Row(**base, **out, status="api_error", error=json.dumps(n["error"], ensure_ascii=False))

    text = n.get("text")
    out.update(answer_text=text, reasoning_text=n.get("reasoning_text"), finish_reason=n.get("finish_reason"))
    if text is None:
        return Row(**base, **out, status="parse_error", parse_error="empty answer")
    try:
        json.loads(text.strip())
        out["answer_exact_json"] = True
    except json.JSONDecodeError:
        out["answer_exact_json"] = False
    try:
        answer = job.task.parse(job.params, text)
    except ParseError as e:
        return Row(**base, **out, status="parse_error", parse_error=str(e))
    return Row(**base, **out, status="ok", answer=answer)


async def run(
    jobs: Iterable[Job],
    out_path: Path,
    complete: Completer | Mapping[str, Completer],
    *,
    concurrency: int = 8,
    experiment: str | None = None,
    resume: bool = True,
    on_row: Callable[[Row], None] | None = None,
) -> list[Row]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    skip = done_keys(out_path) if resume else set()
    todo = [j for j in jobs if j.key() not in skip]
    run_id = f"{utcnow()}_{uuid.uuid4().hex[:8]}"
    sem, lock = asyncio.Semaphore(concurrency), asyncio.Lock()
    rows: list[Row] = []

    with out_path.open("a") as f:

        async def one(job: Job) -> None:
            async with sem:
                c = complete[job.model.resolved_backend] if isinstance(complete, Mapping) else complete
                row = await execute(job, c, run_id, experiment)
            async with lock:
                f.write(row.model_dump_json() + "\n")
                f.flush()
                rows.append(row)
                if on_row:
                    on_row(row)

        await asyncio.gather(*(one(j) for j in todo))
    return rows
