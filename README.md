# henge-bench

A runnable benchmark and paper for Henge swarms (spin-out spec v2, Workstream G). The paper's
numbers are produced by this benchmark: tables are generated from `benchmark/results/*.json` and
never typed by hand.

**Status:** tooling, scorers and tests are in place. There is no benchmark dataset yet and no
results. The leaderboard and every paper table read "No results yet." until real runs exist.

## Layout

```
paper/                 paper source (paper.md) and generated tables (paper/tables/)
client/                pinned Henge client release ref (PINNED.toml, TBD)
eval/
  tasks/               task formats, schemas, eval-v1 sourcing procedure
  splits/              dev / test / heldout manifests with digests (written by freeze)
  scorer/              henge_scorer: deterministic, versioned scorers
  contamination/       henge_contamination: cutoff gate, blocked domains, hit logs, leakage linter
strategies/            one folder per condition or baseline, each with SPEC.md
bundles/               .henge bundles by version for the learning curve (empty)
benchmark/             static leaderboard (index.html, leaderboard.json), results/*.json
scripts/run-bench      run grid, score, write results, regenerate leaderboard and paper tables
src/henge_bench/       runner, providers, conditions, strategies, report, CLI
config/                bench.toml (run grid, model ids TBD), prices.toml (empty)
docs/                  ASC plan (10.6), hand-audit procedure
tests/                 unit tests; synthetic fixtures only
```

## Setup

Python 3.12 with uv; dependencies are pinned in `pyproject.toml` and `uv.lock`.

    uv sync --frozen
    uv run pytest
    uv run ruff check . && uv run ruff format --check .

## Running

    scripts/run-bench                          # core grid from config/bench.toml, then report
    scripts/run-bench run --mode adversarial   # k of N adversarial members
    scripts/run-bench run --mode glyph_ablation
    scripts/run-bench learning-curve --dev <dev.jsonl> --heldout <heldout.jsonl> --bundles bundles/v0.1.0 bundles/v0.2.0
    scripts/run-bench durability --logs r1.jsonl r2.jsonl r3.jsonl --baseline base.jsonl \
        --dataset eval-v1-forecast --strategy henge_swarm --disruption node_kill
    scripts/run-bench report                   # regenerate leaderboard and paper tables only
    scripts/run-bench lint-learnings --bundle bundles/v0.1.0 --heldout <heldout.jsonl>
    scripts/run-bench freeze ...               # see eval/tasks/README.md

A real run needs: a frozen dataset (manifests in `eval/splits/`), model ids in
`config/bench.toml` (the runner refuses while any is TBD), API keys in the environment
(`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` with `OPENAI_BASE_URL`, `OPENROUTER_API_KEY`), and either
metered cost from the provider or a price table in `config/prices.toml`. Keys are read from the
environment only and are never written to results or logs.

Results from the fake provider or synthetic fixtures can never be written to
`benchmark/results/`, and the report rejects them.

## License

MIT, see `LICENSE`.
