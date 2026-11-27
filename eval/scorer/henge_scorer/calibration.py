"""Calibration: reliability-diagram bins and expected calibration error (ECE).

Scorer 1.x uses probability-of-positive calibration, which matches the reliability diagram
for forecasts: M equal-width bins over p in [0, 1]. Bin i holds i/M <= p < (i+1)/M; the last bin
also holds p == 1. ECE = sum over non-empty bins of (n_b / N) * |freq_b - mean_p_b|.
Missing answers (p is None) enter as p = 0.5, as in Brier.
"""

from __future__ import annotations

from collections.abc import Sequence

from henge_scorer.binary import Prediction, _require

DEFAULT_BINS = 10


def bin_index(p: float, n_bins: int) -> int:
    # Rounding guards against float artefacts such as 0.7 * 10 == 7.000000000000001.
    idx = int(round(p * n_bins, 9) // 1)
    return min(max(idx, 0), n_bins - 1)


def reliability_bins(preds: Sequence[Prediction], n_bins: int = DEFAULT_BINS) -> list[dict]:
    _require(preds)
    if n_bins < 1:
        raise ValueError("n_bins must be >= 1")
    acc = [{"n": 0, "sum_p": 0.0, "sum_y": 0} for _ in range(n_bins)]
    for pr in preds:
        b = acc[bin_index(pr.p_eff, n_bins)]
        b["n"] += 1
        b["sum_p"] += pr.p_eff
        b["sum_y"] += 1 if pr.y else 0
    out = []
    for i, b in enumerate(acc):
        n = b["n"]
        out.append(
            {
                "bin": i,
                "lower": i / n_bins,
                "upper": (i + 1) / n_bins,
                "n": n,
                "mean_p": (b["sum_p"] / n) if n else None,
                "observed_freq": (b["sum_y"] / n) if n else None,
            }
        )
    return out


def ece(preds: Sequence[Prediction], n_bins: int = DEFAULT_BINS) -> float:
    bins = reliability_bins(preds, n_bins)
    total = sum(b["n"] for b in bins)
    return sum((b["n"] / total) * abs(b["observed_freq"] - b["mean_p"]) for b in bins if b["n"])
