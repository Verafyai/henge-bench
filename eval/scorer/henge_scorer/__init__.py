"""Deterministic, versioned scorers for henge-bench.

Bump SCORER_VERSION on any change that can alter a score. Results record both the
version and the content digest of this package (see digest.scorer_digest).
"""

SCORER_VERSION = "1.0.0"

from henge_scorer.adversarial import drop_curve  # noqa: E402
from henge_scorer.aggregate import summarize  # noqa: E402
from henge_scorer.binary import Prediction, accuracy, brier  # noqa: E402
from henge_scorer.calibration import ece, reliability_bins  # noqa: E402
from henge_scorer.cost import UsageRecord, cost_per_correct  # noqa: E402
from henge_scorer.durability import durability_metrics  # noqa: E402

__all__ = [
    "SCORER_VERSION",
    "Prediction",
    "UsageRecord",
    "accuracy",
    "brier",
    "cost_per_correct",
    "drop_curve",
    "durability_metrics",
    "ece",
    "reliability_bins",
    "summarize",
]
