# Henge swarm (reference implementation)

N pool members with a diverse model policy, plus jury verification and the Governance and
Moderation Glyphs. This in-repo implementation exists so the protocol can be specified, tested
with the fake provider and run against APIs. Published runs record the pinned Henge client ref
(`client/PINNED.toml`); runs through the client itself are added when a client release is pinned.

Per item:

1. Every active member answers independently.
2. Moderation Glyph (if on): a rationale containing an instruction-injection pattern, a script
   tag or a URL is removed before anyone sees it, the answer gets weight 0, and the member is
   timed out for the next item.
3. Jury: each remaining answer is judged by up to `swarm.jury_size` other active members, in a
   fixed rotation. Each juror returns a support score in [0, 1]. The answer's weight is the mean.
4. The swarm probability is the weight-averaged member probability (plain mean if all weights
   are 0).
5. Reputation: after each item, every weighted member gets 1 if its label agreed with the swarm's
   final label and 0 if not.
6. Governance Glyph (if on): a member whose agreement rate falls below `swarm.eject_below` after
   at least `swarm.eject_min_items` items is ejected for the rest of the run. At least one member
   always remains. Agreement with the swarm is used rather than raw jury support because
   adversarial jurors can drag down honest members' support; the cost is that a persistently
   dissenting honest member can be ejected, which the ablation of this Glyph measures.

Adversarial members (spec 10.3) flip their answer or give confident nonsense, and as jurors
invert their support.

## Glyph ablations (spec 10.7)

`scripts/run-bench run --mode glyph_ablation` runs this strategy under condition (c) with the full
Glyph set, then with each of Strategy, Learnings, Governance and Moderation removed in turn, for
each k in `glyph_ablation.ks` (k = 0 and with adversarial members). The leaderboard reports the
accuracy change. A Glyph whose removal does not lower mean accuracy by more than the larger run
spread is labeled "no measured benefit".
