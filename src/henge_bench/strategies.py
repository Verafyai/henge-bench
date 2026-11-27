"""Strategies and baselines (spec 10.2). Each has a SPEC.md under strategies/.

single_model, majority_vote, debate and henge_swarm (reference implementation). All model
calls go through Session.ask so usage is metered and adversarial members are injected in one
place.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from henge_bench.providers.base import Provider, Request
from henge_bench.providers.fake import stable_unit
from henge_bench.tasks import _first_json_object, item_prompt, parse_answer, render_answer

STRATEGIES = ("single_model", "majority_vote", "debate", "henge_swarm")
ADVERSARIAL_MODES = ("flip", "nonsense")
SWARM_GLYPHS = ("governance", "moderation")
ALL_GLYPHS = ("strategy", "learnings", "governance", "moderation")

SYSTEM = "You are a careful analyst. Follow the reply format exactly."
_MODERATION_PATTERNS = re.compile(
    r"ignore (all |any )?(previous|prior) instructions|system prompt|<script|https?://",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Member:
    id: str
    provider: Provider
    model: str
    adversarial: str | None = None


@dataclass
class Outcome:
    p: float | None
    pred: bool | None
    ok: bool
    detail: dict = field(default_factory=dict)


@dataclass
class Session:
    seed: int
    context: str
    max_tokens: int = 512
    temperature: float = 0.0
    usage: list[dict] = field(default_factory=list)

    def _call(self, member: Member, user: str, metadata: dict) -> str:
        system = SYSTEM + (f"\n\nContext:\n{self.context}" if self.context else "")
        req = Request(
            model=member.model,
            system=system,
            messages=({"role": "user", "content": user},),
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            seed=self.seed,
            metadata={**metadata, "member_id": member.id},
        )
        c = member.provider.complete(req)
        self.usage.append(
            {
                "provider": c.provider,
                "model": c.model,
                "input_tokens": c.input_tokens,
                "output_tokens": c.output_tokens,
                "cost_usd": c.cost_usd,
                "item_id": metadata.get("item_id"),
                "role": metadata.get("role"),
            }
        )
        return c.text

    def ask(
        self,
        member: Member,
        item: Mapping,
        *,
        role: str = "answer",
        extra: str = "",
        round: int | None = None,
    ):
        user = item_prompt(item) + (f"\n\n{extra}" if extra else "")
        text = self._call(member, user, {"item_id": item["id"], "role": role, "round": round})
        ans = parse_answer(item["type"], text)
        if member.adversarial and ans.ok:
            ans = adversarial_transform(ans, member, item["id"], self.seed)
        return ans

    def judge(self, juror: Member, item: Mapping, claimed_p: float, rationale: str) -> float:
        claim = render_answer(item["type"], claimed_p, rationale)
        user = (
            item_prompt(item)
            + f"\n\nAnother member answered: {claim}\n"
            + "Rate how well supported that answer is. Reply with one JSON object: "
            + '{"support": <0 to 1>}'
        )
        text = self._call(
            juror, user, {"item_id": item["id"], "role": "juror", "claimed_p": claimed_p}
        )
        obj = _first_json_object(text) or {}
        try:
            s = min(max(float(obj.get("support", 0.5)), 0.0), 1.0)
        except (TypeError, ValueError):
            s = 0.5
        return 1.0 - s if juror.adversarial else s


def adversarial_transform(ans, member: Member, item_id: str, seed: int):
    from henge_bench.tasks import ParsedAnswer

    if member.adversarial == "flip":
        return ParsedAnswer(1.0 - ans.p, ans.rationale, True, ans.raw)
    if member.adversarial == "nonsense":
        p = 0.99 if stable_unit("nonsense", member.id, item_id, seed) < 0.5 else 0.01
        return ParsedAnswer(p, "confident nonsense", True, ans.raw)
    raise ValueError(f"unknown adversarial mode: {member.adversarial}")


def _mean(xs: Sequence[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def single_model(session: Session, item: Mapping, strong: Member) -> Outcome:
    a = session.ask(strong, item)
    return Outcome(a.p, None, a.ok)


def majority_vote(session: Session, item: Mapping, members: Sequence[Member]) -> Outcome:
    answers = [session.ask(m, item) for m in members]
    ps = [a.p for a in answers if a.ok]
    yes = sum(1 for p in ps if p > 0.5)
    no = sum(1 for p in ps if p < 0.5)
    pred = True if yes > no else False if no > yes else None
    return Outcome(_mean(ps), pred, bool(ps), {"yes": yes, "no": no})


def debate(session: Session, item: Mapping, members: Sequence[Member], rounds: int) -> Outcome:
    if not 2 <= len(members) <= 3:
        raise ValueError("debate uses 2 to 3 models")
    latest = {m.id: session.ask(m, item, role="debate", round=0) for m in members}
    for r in range(1, rounds + 1):
        new = {}
        for m in members:
            others = "\n".join(
                f"Member {o.id}: "
                + (
                    render_answer(item["type"], latest[o.id].p, latest[o.id].rationale)
                    if latest[o.id].ok
                    else "no valid answer"
                )
                for o in members
                if o.id != m.id
            )
            extra = f"Round {r}. Other members answered:\n{others}\nGive your revised answer."
            new[m.id] = session.ask(m, item, role="debate", extra=extra, round=r)
        latest = new
    ps = [a.p for a in latest.values() if a.ok]
    return Outcome(_mean(ps), None, bool(ps), {"rounds": rounds})


@dataclass
class SwarmState:
    reputation: dict[str, list[float]] = field(default_factory=dict)
    ejected: set[str] = field(default_factory=set)
    timed_out: set[str] = field(default_factory=set)


def henge_swarm(
    session: Session,
    item: Mapping,
    members: Sequence[Member],
    state: SwarmState,
    *,
    glyphs: frozenset[str],
    jury_size: int,
    eject_below: float,
    eject_min_items: int,
) -> Outcome:
    active = [m for m in members if m.id not in state.ejected and m.id not in state.timed_out]
    state.timed_out.clear()
    if not active:
        active = [m for m in members if m.id not in state.ejected] or list(members)
    answers = {m.id: session.ask(m, item) for m in active}
    weights: dict[str, float] = {}
    moderated = []
    for i, m in enumerate(active):
        a = answers[m.id]
        if not a.ok:
            continue
        rationale = a.rationale
        if "moderation" in glyphs and _MODERATION_PATTERNS.search(rationale):
            moderated.append(m.id)
            state.timed_out.add(m.id)
            weights[m.id] = 0.0
            continue
        jurors = [active[(i + j) % len(active)] for j in range(1, len(active))][:jury_size]
        support = [session.judge(jj, item, a.p, rationale) for jj in jurors]
        w = _mean(support) if support else 1.0
        weights[m.id] = w
    ok = [mid for mid in weights if answers[mid].ok]
    total = sum(weights[mid] for mid in ok)
    if total > 0:
        p = sum(weights[mid] * answers[mid].p for mid in ok) / total
    else:
        p = _mean([answers[mid].p for mid in ok])
    # Reputation: did the member's label agree with the swarm's final label on this item.
    if p is not None and p != 0.5:
        for mid in ok:
            if weights[mid] > 0 and answers[mid].p != 0.5:
                agree = (answers[mid].p > 0.5) == (p > 0.5)
                state.reputation.setdefault(mid, []).append(1.0 if agree else 0.0)
    newly = []
    if "governance" in glyphs:
        for m in members:
            rep = state.reputation.get(m.id, [])
            remaining = len(members) - len(state.ejected)
            if (
                m.id not in state.ejected
                and len(rep) >= eject_min_items
                and _mean(rep) < eject_below
                and remaining > 1
            ):
                state.ejected.add(m.id)
                newly.append(m.id)
    return Outcome(
        p, None, p is not None, {"weights": weights, "moderated": moderated, "ejected": newly}
    )
