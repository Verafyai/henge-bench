"""Mean and spread across runs. The benchmark requires at least MIN_RUNS runs per condition."""

from __future__ import annotations

import math
from collections.abc import Sequence

MIN_RUNS = 3


def summarize(values: Sequence[float | None]) -> dict:
    xs = [float(v) for v in values if v is not None]
    n = len(xs)
    if n == 0:
        return {
            "n": 0,
            "mean": None,
            "std": None,
            "min": None,
            "max": None,
            "missing": len(values),
            "insufficient_runs": True,
        }
    mean = sum(xs) / n
    std = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1)) if n > 1 else None
    return {
        "n": n,
        "mean": mean,
        "std": std,
        "min": min(xs),
        "max": max(xs),
        "missing": len(values) - n,
        "insufficient_runs": n < MIN_RUNS,
    }
