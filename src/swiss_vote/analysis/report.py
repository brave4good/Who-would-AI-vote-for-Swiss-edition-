"""Write the analysis tables for a set of result files to one folder."""

from __future__ import annotations

import csv
import hashlib
import json
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .summary import summarize
from .tables import call_rows, load_rows, vote_rows


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def write_report(inputs: Sequence[str | Path], out_dir: str | Path) -> dict[str, Any]:
    """Read result JSONL files and write calls.csv, votes.csv, summary.csv,
    summary_by_language.csv and inputs.json (file hashes) to out_dir."""
    paths = [Path(p) for p in inputs]
    out = Path(out_dir)
    if any(out.resolve() == p.resolve().parent for p in paths):
        raise ValueError("write the report to its own folder, not next to the result files")
    out.mkdir(parents=True, exist_ok=True)
    rows = list(load_rows(paths))
    calls, votes = call_rows(rows), vote_rows(rows)
    _write_csv(out / "calls.csv", calls)
    _write_csv(out / "votes.csv", votes)
    _write_csv(out / "summary.csv", summarize(votes, pool_languages=True))
    _write_csv(out / "summary_by_language.csv", summarize(votes))
    meta = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": [{"file": str(p), "sha256": _sha256(p), "rows": sum(1 for c in calls if c["source"].startswith(p.name + ":"))} for p in paths],
        "calls": len(calls),
        "votes": len(votes),
    }
    (out / "inputs.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta
