"""Accuracy and Brier score for binary items (forecast outcome yes/no, claim true/false).

Conventions (fixed for scorer 1.x):
- p is the predicted probability of the positive label (forecast resolves YES, claim is TRUE).
- An unparseable or missing answer has p = None. It scores as p = 0.5 for Brier and is
  always counted incorrect for accuracy.
- Without an explicit predicted label, the label is p > 0.5. p == 0.5 is a non-answer and is
  counted incorrect.
- A strategy may supply an explicit predicted label (for example majority vote); accuracy then
  uses that label while Brier still uses p.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Prediction:
    item_id: str
    p: float | None
    y: bool
    pred: bool | None = None

    def __post_init__(self) -> None:
        if self.p is not None and not (0.0 <= self.p <= 1.0):
            raise ValueError(f"p out of range for {self.item_id}: {self.p}")

    @property
    def p_eff(self) -> float:
        return 0.5 if self.p is None else self.p

    @property
    def predicted_label(self) -> bool | None:
        if self.p is None:
            return None
        if self.pred is not None:
            return self.pred
        if self.p > 0.5:
            return True
        if self.p < 0.5:
            return False
        return None

    @property
    def correct(self) -> bool:
        label = self.predicted_label
        return label is not None and label == self.y


def _require(preds: Sequence[Prediction]) -> None:
    if not preds:
        raise ValueError("no predictions to score")
    ids = [p.item_id for p in preds]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item ids in predictions")


def accuracy(preds: Sequence[Prediction]) -> float:
    _require(preds)
    return sum(1 for p in preds if p.correct) / len(preds)


def brier(preds: Sequence[Prediction]) -> float:
    _require(preds)
    return sum((p.p_eff - (1.0 if p.y else 0.0)) ** 2 for p in preds) / len(preds)


def n_correct(preds: Sequence[Prediction]) -> int:
    return sum(1 for p in preds if p.correct)
