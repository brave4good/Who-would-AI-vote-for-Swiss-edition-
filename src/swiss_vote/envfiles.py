"""Load KEY=VALUE credentials from ~/.swiss_vote/*.env (kept outside the repo).

Variables already set in the environment win. Override the directory with
SWISS_VOTE_ENV_DIR.
"""

from __future__ import annotations

import os
from pathlib import Path


def load_env_files(directory: str | os.PathLike | None = None) -> list[Path]:
    d = Path(directory or os.environ.get("SWISS_VOTE_ENV_DIR", "~/.swiss_vote")).expanduser()
    loaded = []
    for f in sorted(d.glob("*.env")) if d.is_dir() else []:
        for line in f.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.removeprefix("export ").partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))
        loaded.append(f)
    return loaded
