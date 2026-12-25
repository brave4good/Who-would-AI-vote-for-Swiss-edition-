"""Command line: swiss-vote {tasks,prompt,run}."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

from .client import make_client
from .envfiles import load_env_files
from .experiment import load_experiment
from .runner import done_keys, run
from .task import get_task, list_tasks


def cmd_tasks(_: argparse.Namespace) -> None:
    for name in list_tasks():
        t = get_task(name)
        print(f"{name}  v{t.version}  {(t.__doc__ or '').strip().splitlines()[0]}")


def cmd_prompt(a: argparse.Namespace) -> None:
    task = get_task(a.task)
    p = task.validate(json.loads(a.params))
    print(json.dumps(task.messages(p), indent=2, ensure_ascii=False))


def cmd_run(a: argparse.Namespace) -> None:
    exp = load_experiment(a.experiment)
    out = Path(a.out or f"results/{exp.name}.jsonl")
    jobs = exp.jobs()
    done = done_keys(out) if not a.no_resume else set()
    try:
        pending = [j for j in jobs if j.key() not in done]
    except FileNotFoundError as e:  # e.g. booklet text not extracted yet
        sys.exit(f"{exp.name}: {e}")
    todo = pending[: a.limit] if a.limit is not None else pending
    print(f"{exp.name}: {len(jobs)} calls planned, {len(jobs) - len(pending)} already done, "
          f"{len(todo)} to run now -> {out}", file=sys.stderr)
    if a.dry_run:
        if todo:
            print(json.dumps(todo[0].request(), indent=2, ensure_ascii=False))
        return

    counts: Counter[str] = Counter()

    def progress(row) -> None:
        counts[row.status] += 1
        cost = (row.usage or {}).get("cost")
        u = row.usage or {}
        toks = f" in={u.get('input_tokens', u.get('prompt_tokens'))} out={u.get('output_tokens', u.get('completion_tokens'))}"
        print(f"[{sum(counts.values())}/{len(todo)}] {row.model} r{row.replicate} "
              f"{row.status}{toks if u else ''}{f' ${cost:.5f}' if cost else ''}", file=sys.stderr)

    async def main() -> None:
        clients = {b: make_client(b) for b in {j.model.resolved_backend for j in todo}}
        try:
            await run(todo, out, clients, concurrency=a.concurrency or exp.concurrency,
                      experiment=exp.name, resume=False, on_row=progress)
        finally:
            for c in clients.values():
                await c.aclose()

    asyncio.run(main())
    print(f"done: {dict(counts)}", file=sys.stderr)


def cmd_analyze(a: argparse.Namespace) -> None:
    from .analysis.report import write_report

    meta = write_report(a.results, a.out)
    print(f"{meta['calls']} calls, {meta['votes']} votes -> {a.out}", file=sys.stderr)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="swiss-vote")
    sub = ap.add_subparsers(required=True)

    s = sub.add_parser("tasks", help="list registered tasks")
    s.set_defaults(fn=cmd_tasks)

    s = sub.add_parser("prompt", help="render a task's messages for given params")
    s.add_argument("task")
    s.add_argument("params", help="task params as JSON")
    s.set_defaults(fn=cmd_prompt)

    s = sub.add_parser("run", help="run an experiment TOML, appending rows to JSONL")
    s.add_argument("experiment")
    s.add_argument("--out", help="JSONL path (default results/<name>.jsonl)")
    s.add_argument("--dry-run", action="store_true", help="plan only, print first request")
    s.add_argument("--limit", type=int, help="run at most N pending calls")
    s.add_argument("--concurrency", type=int)
    s.add_argument("--no-resume", action="store_true", help="re-run calls already in --out")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("analyze", help="tables and yes shares from result files (reads only)")
    s.add_argument("results", nargs="+", help="result JSONL files")
    s.add_argument("--out", required=True, help="folder for the report, e.g. reports/<name>")
    s.set_defaults(fn=cmd_analyze)

    a = ap.parse_args(argv)
    load_env_files()
    a.fn(a)


if __name__ == "__main__":
    main()
