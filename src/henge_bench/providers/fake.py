"""Deterministic fake provider for tests. Never contacts any service.

A responder maps a Request to response text. oracle_responder builds one from an answer key
(test fixtures only): each (model, item, seed, role) gets a deterministic pseudo-random draw,
answers correctly with probability `skill`, and as a juror supports answers on the true side.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping

from henge_bench.providers.base import Completion, Request
from henge_bench.tokens import count_tokens


def stable_unit(*parts) -> float:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:15], 16) / 16**15


def oracle_responder(
    answer_key: Mapping[str, tuple[str, bool]],
    skill: Mapping[str, float] | float = 0.75,
    confidence: float = 0.8,
) -> Callable[[Request], str]:
    """answer_key: item_id -> (kind, label)."""

    def respond(req: Request) -> str:
        md = req.metadata
        kind, label = answer_key[md["item_id"]]
        s = skill if isinstance(skill, float) else skill.get(req.model, 0.75)
        if md.get("role") == "juror":
            claimed = float(md["claimed_p"]) > 0.5
            return json.dumps({"support": 0.8 if claimed == label else 0.2})
        draw = stable_unit(req.model, md["item_id"], req.seed, md.get("role"), md.get("round"))
        side = label if draw < s else (not label)
        p = confidence if side else 1 - confidence
        if kind == "forecast":
            return json.dumps({"p_yes": p, "rationale": "fake"})
        return json.dumps(
            {"verdict": "true" if side else "false", "confidence": confidence, "rationale": "fake"}
        )

    return respond


class FakeProvider:
    name = "fake"

    def __init__(
        self,
        responder: Callable[[Request], str] | None = None,
        cost_per_call_usd: float | None = None,
    ):
        self.responder = responder or (lambda req: "{}")
        self.cost_per_call_usd = cost_per_call_usd
        self.calls: list[Request] = []

    def complete(self, req: Request) -> Completion:
        self.calls.append(req)
        text = self.responder(req)
        prompt = req.system + "".join(m["content"] for m in req.messages)
        return Completion(
            text=text,
            input_tokens=count_tokens(prompt),
            output_tokens=count_tokens(text),
            cost_usd=self.cost_per_call_usd,
            provider=self.name,
            model=req.model,
        )
