import pytest

from henge_scorer import Prediction, ece, reliability_bins
from henge_scorer.calibration import bin_index


def test_bin_edges():
    assert bin_index(0.0, 10) == 0
    assert bin_index(0.1, 10) == 1
    assert bin_index(0.7, 10) == 7
    assert bin_index(0.3, 10) == 3
    assert bin_index(0.0999999, 10) == 0
    assert bin_index(1.0, 10) == 9


def test_reliability_bins_and_ece_hand_computed():
    preds = [
        Prediction("a", 0.15, True),
        Prediction("b", 0.15, False),
        Prediction("c", 0.85, True),
        Prediction("d", 0.85, True),
    ]
    bins = reliability_bins(preds, 10)
    assert len(bins) == 10
    assert bins[1]["n"] == 2 and bins[1]["observed_freq"] == 0.5
    assert bins[8]["n"] == 2 and bins[8]["observed_freq"] == 1.0
    assert bins[0]["n"] == 0 and bins[0]["mean_p"] is None
    # ECE = 0.5*|0.5-0.15| + 0.5*|1.0-0.85|
    assert ece(preds, 10) == pytest.approx(0.5 * 0.35 + 0.5 * 0.15)


def test_perfectly_calibrated_is_zero():
    preds = [Prediction(f"y{i}", 0.25, i == 0) for i in range(4)]
    assert ece(preds, 10) == pytest.approx(0.0)


def test_bins_sum_to_n_and_missing_is_half():
    preds = [Prediction("a", None, True), Prediction("b", 0.99, False)]
    bins = reliability_bins(preds, 5)
    assert sum(b["n"] for b in bins) == 2
    assert bins[2]["n"] == 1 and bins[2]["mean_p"] == 0.5
