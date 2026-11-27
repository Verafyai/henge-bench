"""Adversarial-member drop curve.

Input: for each k (number of adversarial members out of N), the per-run values of one metric.
Output: one row per k with mean, spread and the drop versus k = 0. The drop is oriented so that
a positive number always means "worse": for higher-is-better metrics drop = mean(0) - mean(k),
for lower-is-better metrics drop = mean(k) - mean(0).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from henge_scorer.aggregate import summarize


def drop_curve(values_by_k: Mapping[int, Sequence[float]], direction: str) -> list[dict]:
    if direction not in {"higher_is_better", "lower_is_better"}:
        raise ValueError(f"bad direction: {direction}")
    if 0 not in values_by_k:
        raise ValueError("drop curve needs k = 0 as the reference")
    base = summarize(values_by_k[0])["mean"]
    rows = []
    for k in sorted(values_by_k):
        s = summarize(values_by_k[k])
        drop = (base - s["mean"]) if direction == "higher_is_better" else (s["mean"] - base)
        rows.append({"k": k, **s, "drop": drop})
    return rows
