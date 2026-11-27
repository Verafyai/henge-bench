import pytest

from henge_scorer import Prediction, accuracy, brier
from henge_scorer.binary import n_correct


def test_accuracy_and_brier_hand_computed():
    preds = [
        Prediction("a", 0.9, True),  # correct, (0.1)^2 = 0.01
        Prediction("b", 0.2, False),  # correct, 0.04
        Prediction("c", 0.6, False),  # wrong, 0.36
        Prediction("d", None, True),  # missing: wrong, 0.25
    ]
    assert accuracy(preds) == pytest.approx(0.5)
    assert brier(preds) == pytest.approx((0.01 + 0.04 + 0.36 + 0.25) / 4)
    assert n_correct(preds) == 2


def test_half_is_never_correct_and_explicit_label_wins():
    assert not Prediction("x", 0.5, True).correct
    assert not Prediction("x", 0.5, False).correct
    assert Prediction("x", 0.5, True, pred=True).correct
    assert not Prediction("x", 0.9, True, pred=False).correct


def test_validation():
    with pytest.raises(ValueError):
        Prediction("x", 1.2, True)
    with pytest.raises(ValueError):
        accuracy([])
    with pytest.raises(ValueError):
        brier([Prediction("x", 0.1, True), Prediction("x", 0.2, True)])


def test_perfect_and_worst_brier():
    assert brier([Prediction("a", 1.0, True), Prediction("b", 0.0, False)]) == 0.0
    assert brier([Prediction("a", 0.0, True), Prediction("b", 1.0, False)]) == 1.0
