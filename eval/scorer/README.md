# eval/scorer

Deterministic scorers, package `henge_scorer`, version `SCORER_VERSION` in `__init__.py`.
Every result file records the scorer version and a content digest of this package. Bump the
version (and note it in CHANGELOG.md) for any change that can alter a score.

| Module | Metric | Definition |
|---|---|---|
| `binary.py` | accuracy | share correct; label is p > 0.5 unless the strategy gives one; p = 0.5 or missing is wrong |
| `binary.py` | Brier | mean (p - y)^2; a missing answer counts as p = 0.5 |
| `calibration.py` | reliability bins, ECE | 10 equal-width bins over p; ECE = sum (n_b/N) abs(freq_b - mean_p_b) |
| `cost.py` | cost per correct answer | metered cost_usd per call, else operator price table; unavailable if unpriced or no correct answers |
| `durability.py` | completion rate, duplicate submissions, added latency | from Temporal run logs against a no-kill baseline |
| `adversarial.py` | drop curve | score at each k of N adversarial members, drop versus k = 0, positive means worse |
| `aggregate.py` | mean and spread | mean, sample std, min, max over runs; flags fewer than 3 runs |
| `digest.py` | digests | dataset, file tree (spec 6.6 construction) and scorer digests |

The scorer runs only in henge-bench, never on member machines (spec 6.4).
