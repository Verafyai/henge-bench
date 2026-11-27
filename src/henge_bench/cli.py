"""henge-bench command line. Invoke through scripts/run-bench."""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys
from pathlib import Path

from henge_bench.paths import RESULTS_DIR, ROOT, SPLITS_DIR, TASKS_DIR

DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash
DOC_SUFFIXES = {".md", ".html", ".txt", ".toml", ".yaml", ".yml", ".json"}
SKIP_DIRS = {".git", ".venv", "node_modules", ".pytest_cache", ".ruff_cache", "__pycache__"}


def _items(path: str):
    from henge_bench.tasks import load_items

    return load_items(Path(path))


def _private(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute() and os.environ.get("HENGE_PRIVATE_DIR"):
        p = Path(os.environ["HENGE_PRIVATE_DIR"]) / p
    return p


def cmd_run(a) -> int:
    from henge_bench.runner import load_config, run_bench

    cfg = load_config(Path(a.config))
    tasks = a.tasks or cfg["run"].get("tasks")
    if not tasks:
        print("No task file configured. eval-v1 is not built yet; see eval/tasks/README.md.")
        return 2
    path = _private(tasks)
    if not path.exists():
        print(f"Task file not found: {tasks}. See eval/tasks/README.md.")
        return 2
    written = run_bench(cfg, _items(str(path)), mode=a.mode, out_dir=Path(a.out))
    for w in written:
        print(f"wrote {w}")
    return 0


def cmd_learning_curve(a) -> int:
    from henge_bench.runner import load_config, run_learning_curve

    cfg = load_config(Path(a.config))
    written = run_learning_curve(
        cfg,
        _items(a.dev),
        _items(str(_private(a.heldout))),
        [Path(b) for b in a.bundles],
        out_dir=Path(a.out),
    )
    for w in written:
        print(f"wrote {w}")
    return 0


def cmd_durability(a) -> int:
    from henge_bench.runner import ingest_durability

    p = ingest_durability(
        [Path(x) for x in a.logs],
        [Path(x) for x in a.baseline],
        dataset=a.dataset,
        strategy=a.strategy,
        disruption=a.disruption,
        out_dir=Path(a.out),
    )
    print(f"wrote {p}")
    return 0


def cmd_report(a) -> int:
    from henge_bench.report import regenerate

    tables = regenerate(Path(a.results))
    n = sum(len(v) for v in tables.values())
    print(f"leaderboard and paper tables regenerated ({n} rows)")
    return 0


def cmd_lint_learnings(a) -> int:
    from henge_bench.context import load_bundle
    from henge_contamination import lint_learnings

    bundle = load_bundle(Path(a.bundle))
    held = _items(str(_private(a.heldout)))
    findings = lint_learnings(bundle.learnings(), held)
    for f in findings:
        # Only ids and scores are printed, never held-out text.
        print(
            f"LEAK learning={f.learning_id} item={f.item_id} field={f.field} "
            f"method={f.method} score={f.score:.3f}"
        )
    print(f"{len(findings)} finding(s)")
    return 1 if findings else 0


def cmd_freeze(a) -> int:
    from henge_bench.tasks import is_synthetic, make_splits, write_jsonl

    items = _items(a.items)
    if is_synthetic(items):
        print("Refusing to freeze synthetic fixtures as a benchmark dataset.")
        return 2
    salt = os.environ.get("HENGE_SPLIT_SALT", "")
    if not salt:
        print("Set HENGE_SPLIT_SALT (kept private) before freezing.")
        return 2
    ratios = {k: float(v) for k, v in (r.split("=") for r in a.ratios.split(","))}
    splits = make_splits(items, salt, ratios)
    private = Path(a.private_out).resolve()
    if ROOT.resolve() in private.parents or private == ROOT.resolve():
        print("--private-out must be outside the repository.")
        return 2
    mdir = SPLITS_DIR / a.dataset
    mdir.mkdir(parents=True, exist_ok=True)
    for name, s in splits.items():
        (mdir / f"{name}.manifest.json").write_text(
            json.dumps({"dataset": a.dataset, **s["manifest"]}, indent=2) + "\n", encoding="utf-8"
        )
        if name == "dev":
            write_jsonl(TASKS_DIR / a.family / a.dataset / "dev.jsonl", s["items"])
        else:
            write_jsonl(private / a.dataset / f"{name}.jsonl", s["items"])
        print(f"{name}: {s['manifest']['count']} items, {s['manifest']['digest']}")
    return 0


def cmd_verify(a) -> int:
    from henge_scorer.digest import dataset_digest

    items = _items(a.items)
    m = json.loads((SPLITS_DIR / a.dataset / f"{a.split}.manifest.json").read_text())
    ok = dataset_digest(items) == m["digest"]
    print("digest ok" if ok else "DIGEST MISMATCH")
    return 0 if ok else 1


def cmd_audit_sample(a) -> int:
    d = json.loads(Path(a.result).read_text(encoding="utf-8"))
    rows = [{"seed": r["seed"], **p} for r in d["runs"] for p in r["predictions"]]
    rng = random.Random(f"audit:{d['result_id']}:{a.seed}")
    sample = sorted(rng.sample(rows, min(a.n, len(rows))), key=lambda r: (r["seed"], r["item_id"]))
    w = csv.writer(sys.stdout)
    w.writerow(
        [
            "result_id",
            "seed",
            "item_id",
            "p",
            "pred",
            "y",
            "correct",
            "auditor_agrees",
            "auditor_note",
        ]
    )
    for r in sample:
        w.writerow(
            [
                d["result_id"],
                r["seed"],
                r["item_id"],
                r["p"],
                r["pred"],
                r["y"],
                r["correct"],
                "",
                "",
            ]
        )
    return 0


def find_dashes(root: Path = ROOT) -> list[str]:
    hits = []
    for p in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in p.parts) or not p.is_file():
            continue
        if p.suffix not in DOC_SUFFIXES and p.name not in {"LICENSE", "run-bench"}:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            if any(d in line for d in DASHES):
                hits.append(f"{p.relative_to(root)}:{n}")
    return hits


def cmd_check_docs(a) -> int:
    hits = find_dashes()
    for h in hits:
        print(f"em or en dash: {h}")
    return 1 if hits else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="run-bench")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="strategies x conditions x seeds on a frozen split")
    r.add_argument("--config", default=str(ROOT / "config" / "bench.toml"))
    r.add_argument("--mode", default="core", choices=["core", "adversarial", "glyph_ablation"])
    r.add_argument("--tasks", help="item JSONL (relative paths resolve under HENGE_PRIVATE_DIR)")
    r.add_argument("--out", default=str(RESULTS_DIR))
    r.set_defaults(fn=cmd_run)

    lc = sub.add_parser("learning-curve", help="score each bundle version on dev and held-out")
    lc.add_argument("--config", default=str(ROOT / "config" / "bench.toml"))
    lc.add_argument("--dev", required=True)
    lc.add_argument("--heldout", required=True)
    lc.add_argument("--bundles", nargs="+", required=True)
    lc.add_argument("--out", default=str(RESULTS_DIR))
    lc.set_defaults(fn=cmd_learning_curve)

    du = sub.add_parser("durability", help="score Temporal kill-run logs")
    du.add_argument("--logs", nargs="+", required=True)
    du.add_argument("--baseline", nargs="+", required=True)
    du.add_argument("--dataset", required=True)
    du.add_argument("--strategy", required=True)
    du.add_argument("--disruption", required=True, help="for example node_kill or worker_kill")
    du.add_argument("--out", default=str(RESULTS_DIR))
    du.set_defaults(fn=cmd_durability)

    rp = sub.add_parser("report", help="regenerate leaderboard and paper tables from results")
    rp.add_argument("--results", default=str(RESULTS_DIR))
    rp.set_defaults(fn=cmd_report)

    ll = sub.add_parser("lint-learnings", help="held-out answer leakage linter")
    ll.add_argument("--bundle", required=True)
    ll.add_argument("--heldout", required=True)
    ll.set_defaults(fn=cmd_lint_learnings)

    fr = sub.add_parser("freeze", help="split items, write manifests with digests")
    fr.add_argument("--items", required=True)
    fr.add_argument("--dataset", required=True, help="for example eval-v1-forecast")
    fr.add_argument(
        "--family", required=True, choices=["forecasting-resolved", "factcheck-verdicts"]
    )
    fr.add_argument("--ratios", default="dev=0.3,test=0.4,heldout=0.3")
    fr.add_argument("--private-out", required=True)
    fr.set_defaults(fn=cmd_freeze)

    ve = sub.add_parser("verify", help="check an item file against its split manifest digest")
    ve.add_argument("--items", required=True)
    ve.add_argument("--dataset", required=True)
    ve.add_argument("--split", required=True)
    ve.set_defaults(fn=cmd_verify)

    au = sub.add_parser("audit-sample", help="CSV of scorer decisions for hand audit")
    au.add_argument("--result", required=True)
    au.add_argument("--n", type=int, default=20)
    au.add_argument("--seed", type=int, default=0)
    au.set_defaults(fn=cmd_audit_sample)

    cd = sub.add_parser("check-docs", help="fail on em or en dashes in docs")
    cd.set_defaults(fn=cmd_check_docs)

    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except Exception as e:  # RunRefused and friends: clear message, no traceback, no secrets
        from henge_bench.runner import RunRefused

        if isinstance(e, RunRefused):
            print(f"refused: {e}")
            return 2
        raise


if __name__ == "__main__":
    raise SystemExit(main())
