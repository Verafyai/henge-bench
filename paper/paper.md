# Does a Henge help? A runnable benchmark for swarm forecasting and fact-checking

Draft. Every number in this paper comes from `benchmark/results/*.json` through
`scripts/run-bench report`. Tables between the generated markers are overwritten on each run and
are never edited by hand. Until results exist, each table reads "No results yet."

## 1. Question

Henge lets many independent nodes, often running different model families, answer the same task
under shared strategies, shared learnings and a governance that can eject bad members. We ask two
questions:

1. Does a `.henge` bundle (strategies plus learnings, capped at `learnings.max_context_tokens`)
   help a single frontier model beyond what an equal amount of generic text does?
2. Does a Henge swarm beat a single strong model, majority vote and debate on accuracy,
   calibration, cost per correct answer, robustness to adversarial members and durability?

## 2. Tasks

- **Resolved forecasting.** Binary questions with known outcomes and a cutoff date. Members may
  use only archive snapshots dated before the cutoff. Scored by Brier score, accuracy and ECE.
- **Fact-check verdicts.** Claims with established true or false verdicts from published
  fact-checks. The fact-check pages are blocked and every blocked hit is logged.

Both have frozen answer keys. Items, splits and digests: `eval/tasks/README.md`,
`eval/splits/README.md`.

## 3. Method

### 3.1 Core experiment

The same frontier model, on the same frozen items, with the same tools, budget and time limit,
under three conditions: (a) no context; (b) generic context of exactly the same bench-token
length as (c); (c) the `.henge` bundle served by the Strategy and Learnings Glyphs.

Baselines on the same items: a single strong model; majority vote of N models; debate between 2
to 3 models for a fixed number of rounds; and the Henge swarm (N members, diverse model policy,
jury verification, Governance and Moderation Glyphs). Specs: `strategies/*/SPEC.md`.

### 3.2 Metrics

Accuracy; Brier score; ECE with a 10-bin reliability diagram; cost per correct answer in USD from
metered usage; adversarial-member robustness as the drop curve over k of N adversarial members;
durability under node and worker kills (completion rate, duplicate submissions, added latency).
At least 3 runs per condition; we report mean and sample standard deviation. Scorer definitions:
`eval/scorer/README.md`. A sample of about 20 scorer decisions per task is hand audited
(`docs/hand-audit.md`) and the audit is published with the results.

### 3.3 Learning curve without memorization

Learnings are trained only on dev. Each bundle version is scored on held-out items it has never
seen. A linter fuzzy-matches learning text against held-out ids, answers, questions and claims
and blocks any version with a finding. Held-out sets rotate per `eval-vN`. We report the
dev-minus-held-out gap.

### 3.4 Glyph ablations

The full bundle is run, then each of the Strategy, Learnings, Governance and Moderation Glyphs is
removed in turn, on held-out items and under adversarial members. A Glyph whose removal does not
lower mean accuracy by more than the larger run spread is labeled "no measured benefit".

## 4. Threat model

What the benchmark defends against, and how:

| Threat | Control |
|---|---|
| Answer lookup after the cutoff | archive-snapshot-only sources dated before the cutoff; undated sources blocked; every refusal logged |
| Reading the published fact-check | blocked domains plus each item's own fact-check URLs, archived copies included; every hit logged |
| Learnings that memorize held-out answers | dev-only learnings; leakage linter on ids, answers, questions and claims |
| Test set overfitting | test served blind; held-out private with digest-only manifests; rotation per dataset version |
| Silent dataset edits | dataset digests checked by the runner; tagged dataset versions are immutable |
| Scorer drift | versioned scorer with a content digest in every result |
| Adversarial members | k of N members flip or give confident nonsense, as answerers and as jurors |
| "More words helped" | condition (b) matches (c) token for token |
| Hand-typed numbers | tables generated from result files only; synthetic results rejected |

Out of scope: a model that already memorized an outcome during pretraining (we report item
dates against each model's stated training cutoff), collusion among more than half the members,
and provider-side nondeterminism beyond what repeated runs capture.

## 5. The blunt risk

On easy tasks, a swarm often does not beat one strong model plus majority vote. The benchmark may
show exactly that, and this paper will say so if it does. That is why the tasks are chosen to
reward diversity (independent sources, different model families) and tamper resistance
(adversarial members, a governance that can eject them). If Henge does not win on those, the
honest result is "the `.henge` bundle helps a single model (c > b > a), and the swarm adds
robustness, not accuracy". That is still a measurable claim, and we will report it as such.

## 6. Results

### 6.1 Core experiment

<!-- BEGIN GENERATED TABLE: core -->
No results yet.
<!-- END GENERATED TABLE -->

### 6.2 Adversarial members

<!-- BEGIN GENERATED TABLE: adversarial -->
No results yet.
<!-- END GENERATED TABLE -->

### 6.3 Glyph ablations

<!-- BEGIN GENERATED TABLE: glyph_ablation -->
No results yet.
<!-- END GENERATED TABLE -->

### 6.4 Learning curve

<!-- BEGIN GENERATED TABLE: learning_curve -->
No results yet.
<!-- END GENERATED TABLE -->

### 6.5 Durability

<!-- BEGIN GENERATED TABLE: durability -->
No results yet.
<!-- END GENERATED TABLE -->

## 7. Reproducing

    uv sync --frozen
    scripts/run-bench            # core grid, then leaderboard and tables
    scripts/run-bench run --mode adversarial
    scripts/run-bench run --mode glyph_ablation

The release tag versions code, scorer, strategies and paper together. Dataset versions are tagged
separately (`eval-v1`) so scores stay comparable across releases.
