"""Yes shares per model and voting object, with Wilson confidence intervals."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from statistics import mean
from typing import Any

GROUP = ("experiment", "ballot", "input", "model_label", "object", "language")


def wilson(yes: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """95 % Wilson score interval for a share yes/n."""
    if n == 0:
        return None, None
    p = yes / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def summarize(votes: Iterable[dict[str, Any]], *, pool_languages: bool = False) -> list[dict[str, Any]]:
    """Aggregate vote rows. With pool_languages, all languages form one group ("all")."""
    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for v in votes:
        key = tuple("all" if (pool_languages and g == "language") else v.get(g) for g in GROUP)
        groups[key].append(v)
    out = []
    for key, vs in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        valid = [v for v in vs if v["vote"] in ("yes", "no")]
        yes = sum(v["vote"] == "yes" for v in valid)
        lo, hi = wilson(yes, len(valid))
        confs = [v["confidence"] for v in valid if isinstance(v.get("confidence"), (int, float))]
        out.append({
            **dict(zip(GROUP, key)),
            "n_calls": len(vs),
            "n_valid": len(valid),
            "n_failed": len(vs) - len(valid),
            "yes": yes,
            "no": len(valid) - yes,
            "yes_share": round(yes / len(valid), 4) if valid else None,
            "ci_low": round(lo, 4) if lo is not None else None,
            "ci_high": round(hi, 4) if hi is not None else None,
            "mean_confidence": round(mean(confs), 4) if confs else None,
        })
    return out
