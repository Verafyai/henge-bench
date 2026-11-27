# Changelog

Releases version code, scorer, strategies and paper together. Dataset versions (`eval-v1`, ...)
are tagged separately and logged in their own section.

## Unreleased

### Added
- Repository layout per spin-out spec v2 section 10: paper, client pin note, eval (tasks, splits,
  scorer, contamination), strategies, bundles, benchmark leaderboard, scripts/run-bench.
- Scorer 1.0.0: accuracy, Brier, reliability bins and ECE, cost per correct answer, durability
  metrics, adversarial drop curve, mean and spread over runs, digests.
- Contamination 1.0.0: cutoff-date source gate, blocked-domain list with hit logging, held-out
  leakage linter.
- Conditions (a), (b), (c); baselines single model, majority vote, debate; Henge swarm reference
  implementation; run modes core, adversarial, glyph ablation, learning curve, durability ingest.
- Providers: OpenAI-compatible and Anthropic adapters (keys from env), deterministic fake provider.
- Synthetic test fixtures (synthetic test fixture, not a benchmark).

### Datasets
- None yet. `eval-v1` follows `eval/tasks/README.md`.
