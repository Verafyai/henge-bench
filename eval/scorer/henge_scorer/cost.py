"""Cost per correct answer from metered usage records.

A usage record is one billed model call. Cost comes from the provider's metered cost
(cost_usd) when present. Otherwise it is computed from an operator-supplied price table keyed by
"provider/model" with USD per million input and output tokens. The scorer never guesses a price:
if any record has neither, the metric is unavailable (None) and the reason is returned.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class UsageRecord:
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None = None
    item_id: str | None = None
    role: str | None = None

    @classmethod
    def from_dict(cls, d: Mapping) -> UsageRecord:
        return cls(
            provider=d["provider"],
            model=d["model"],
            input_tokens=int(d["input_tokens"]),
            output_tokens=int(d["output_tokens"]),
            cost_usd=None if d.get("cost_usd") is None else float(d["cost_usd"]),
            item_id=d.get("item_id"),
            role=d.get("role"),
        )


def total_cost(
    records: Sequence[UsageRecord], prices: Mapping[str, Mapping[str, float]] | None = None
) -> tuple[float | None, str | None]:
    prices = prices or {}
    total = 0.0
    for r in records:
        if r.cost_usd is not None:
            total += r.cost_usd
            continue
        key = f"{r.provider}/{r.model}"
        price = prices.get(key)
        if price is None:
            return None, f"unpriced usage for {key}"
        total += (
            r.input_tokens * float(price["input_per_mtok"])
            + r.output_tokens * float(price["output_per_mtok"])
        ) / 1_000_000
    return total, None


def cost_per_correct(
    records: Sequence[UsageRecord],
    n_correct: int,
    prices: Mapping[str, Mapping[str, float]] | None = None,
) -> dict:
    total, reason = total_cost(records, prices)
    if total is None:
        return {"value": None, "total_usd": None, "n_correct": n_correct, "reason": reason}
    if n_correct <= 0:
        return {"value": None, "total_usd": total, "n_correct": 0, "reason": "no correct answers"}
    return {"value": total / n_correct, "total_usd": total, "n_correct": n_correct, "reason": None}
