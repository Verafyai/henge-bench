# ASC benchmark plan (spec 10.6)

Plan only. Nothing here is implemented yet.

ASC (actually smart contracts, asc.verafy.ai) gets the same method as henge-bench, packaged the
same way: paper, node, eval, strategies, leaderboard, versioned.

## System under test

One ASC node on Temporal, durable like the Lineage Studio. Input per case: contract rules in
English, an event log, and the question to rule on. Output: a ruling with a rationale.

## Tasks

A frozen set of contract-judgment cases with known correct outcomes: rules written in English,
event logs, and the agreed ruling. Sourcing follows the same pattern as `eval/tasks/README.md`:
recorded licenses, a two-person audit, dev, test and held-out splits with digests, and a separate
dataset tag (`asc-eval-v1`). No cases are invented for scoring; synthetic cases are allowed only as
labeled test fixtures.

## Comparisons

1. A plain rules engine: hand-coded predicates over the event log, written from the English rules
   without seeing test or held-out rulings.
2. A single model with no jury.
3. The ASC node with its jury.

## Metrics

- Ruling accuracy against the agreed ruling.
- Consistency across reruns: share of cases with the same ruling over at least 3 runs.
- Adversarial-juror robustness: drop curve as k of N jurors rule adversarially.
- Cost per ruling from metered usage.
- Kill-node durability: completion rate, duplicate rulings and added latency when the node or
  worker is killed mid-case.

## Reuse from henge-bench

`henge_scorer` (accuracy, aggregation, cost, durability, drop curve, digests), the provider
interface and fake provider, the split and freeze tooling, the report generator and the CI
workflow. New pieces: the rules-engine baseline, the ruling schema, and a consistency scorer.

## Steps

1. Write the case schema and sourcing procedure; review with Rex.
2. Build the rules-engine baseline against the dev split only.
3. Freeze `asc-eval-v1`.
4. Run the three comparisons, then the durability runs on Temporal.
5. Generate the leaderboard and paper tables from results only.
