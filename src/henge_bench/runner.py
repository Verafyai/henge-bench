"""Run strategies x conditions x seeds over a frozen split, score, and write result files.

Run modes:
- core: every strategy under every condition (spec 10.2).
- adversarial: k of N members adversarial for each k in adversarial.ks (spec 10.3).
- glyph_ablation: henge_swarm with the full bundle, then minus one Glyph at a time (spec 10.7).
- learning_curve: condition (c) per bundle version, scored on dev and held-out (spec 10.4).
"""

from __future__ import annotations

import datetime as dt
import json
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from henge_bench import BENCH_VERSION
from henge_bench.context import CONDITIONS, condition_context, load_bundle
from henge_bench.paths import BLOCKED_DOMAINS, GENERIC_CORPUS, RESULTS_DIR, ROOT, SPLITS_DIR
from henge_bench.providers import Provider, make_provider
from henge_bench.strategies import (
    ALL_GLYPHS,
    STRATEGIES,
    Member,
    Session,
    SwarmState,
    debate,
    henge_swarm,
    majority_vote,
    single_model,
)
from henge_bench.tasks import is_synthetic, label_of
from henge_bench.tokens import count_tokens
from henge_contamination import BlockedHitLog, BlockList, SourceGate
from henge_scorer import SCORER_VERSION, Prediction, UsageRecord, accuracy, brier, ece, summarize
from henge_scorer.binary import n_correct
from henge_scorer.calibration import reliability_bins
from henge_scorer.cost import cost_per_correct
from henge_scorer.digest import dataset_digest, scorer_digest

MODES = ("core", "adversarial", "glyph_ablation", "learning_curve")
METRIC_DIRECTIONS = {
    "accuracy": "higher_is_better",
    "brier": "lower_is_better",
    "ece": "lower_is_better",
    "cost_per_correct_usd": "lower_is_better",
}


class RunRefused(RuntimeError):
    pass


def load_config(path: Path) -> dict:
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def load_prices(path: Path | None) -> dict:
    if not path or not Path(path).exists():
        return {}
    return tomllib.loads(Path(path).read_text(encoding="utf-8")).get("prices", {})


ProviderFactory = Callable[[Mapping], Provider]


def default_provider_factory(spec: Mapping) -> Provider:
    kwargs = {k: spec[k] for k in ("api_key_env", "base_url") if k in spec}
    return make_provider(spec["provider"], **kwargs)


def build_members(cfg: Mapping, factory: ProviderFactory) -> tuple[Member, list[Member]]:
    mcfg = cfg["members"]
    for spec in [mcfg["strong"], *mcfg["pool"]]:
        if str(spec.get("model", "TBD")).upper() == "TBD":
            raise RunRefused("model ids are TBD in the config; set them before a real run")
    s = mcfg["strong"]
    strong = Member("strong", factory(s), s["model"])
    pool = [
        Member(p.get("id", f"m{i}"), factory(p), p["model"]) for i, p in enumerate(mcfg["pool"])
    ]
    return strong, pool


def with_adversaries(pool: Sequence[Member], k: int, mode: str, seed: int) -> list[Member]:
    """Mark k members adversarial. Which ones rotates with the seed, deterministically."""
    if k > len(pool):
        raise ValueError("k larger than pool")
    n = len(pool)
    picked = {(seed + j) % n for j in range(k)}
    return [replace(m, adversarial=mode) if i in picked else m for i, m in enumerate(pool)]


def run_once(
    *,
    strategy: str,
    items: Sequence[Mapping],
    session: Session,
    strong: Member,
    pool: Sequence[Member],
    cfg: Mapping,
    glyphs: frozenset[str],
) -> list[dict]:
    state = SwarmState()
    rows = []
    for item in sorted(items, key=lambda i: i["id"]):
        if strategy == "single_model":
            o = single_model(session, item, strong)
        elif strategy == "majority_vote":
            o = majority_vote(session, item, pool)
        elif strategy == "debate":
            d = cfg["debate"]
            o = debate(session, item, pool[: d["models"]], d["rounds"])
        elif strategy == "henge_swarm":
            s = cfg["swarm"]
            o = henge_swarm(
                session,
                item,
                pool,
                state,
                glyphs=glyphs,
                jury_size=s["jury_size"],
                eject_below=s["eject_below"],
                eject_min_items=s["eject_min_items"],
            )
        else:
            raise ValueError(f"unknown strategy: {strategy}")
        rows.append(
            {"item_id": item["id"], "p": o.p, "pred": o.pred, "ok": o.ok, "y": label_of(item)}
        )
    return rows


def score_rows(rows: Sequence[dict], usage: Sequence[dict], prices: Mapping, n_bins: int) -> dict:
    preds = [Prediction(r["item_id"], r["p"], r["y"], r["pred"]) for r in rows]
    for r, p in zip(rows, preds, strict=True):
        r["correct"] = p.correct
    cpc = cost_per_correct([UsageRecord.from_dict(u) for u in usage], n_correct(preds), prices)
    return {
        "n_items": len(preds),
        "accuracy": accuracy(preds),
        "brier": brier(preds),
        "ece": ece(preds, n_bins),
        "reliability_bins": reliability_bins(preds, n_bins),
        "cost_per_correct_usd": cpc["value"],
        "cost": cpc,
        "parse_failures": sum(1 for r in rows if not r["ok"]),
        "input_tokens": sum(u["input_tokens"] for u in usage),
        "output_tokens": sum(u["output_tokens"] for u in usage),
    }


def _variants(cfg: Mapping, mode: str) -> list[dict]:
    run = cfg["run"]
    full = frozenset(run.get("glyphs", ALL_GLYPHS))
    if mode == "core":
        return [
            {"strategy": s, "condition": c, "glyphs": full, "k": 0}
            for s in run["strategies"]
            for c in run["conditions"]
        ]
    if mode == "adversarial":
        a = cfg["adversarial"]
        return [
            {
                "strategy": s,
                "condition": a["condition"],
                "glyphs": full,
                "k": k,
                "adversarial_mode": a["mode"],
            }
            for s in a["strategies"]
            for k in a["ks"]
        ]
    if mode == "glyph_ablation":
        g = cfg["glyph_ablation"]
        out = []
        for k in g.get("ks", [0]):
            out.append(
                {
                    "strategy": "henge_swarm",
                    "condition": "henge_bundle",
                    "glyphs": full,
                    "k": k,
                    "ablated": None,
                    "adversarial_mode": g.get("adversarial_mode"),
                }
            )
            for glyph in g["glyphs"]:
                out.append(
                    {
                        "strategy": "henge_swarm",
                        "condition": "henge_bundle",
                        "glyphs": full - {glyph},
                        "k": k,
                        "ablated": glyph,
                        "adversarial_mode": g.get("adversarial_mode"),
                    }
                )
        return out
    raise ValueError(f"unknown mode: {mode}")


def check_digest(dataset: str, split: str, items: Sequence[Mapping], digest: str) -> None:
    mpath = SPLITS_DIR / dataset / f"{split}.manifest.json"
    if not mpath.exists():
        raise RunRefused(f"no frozen manifest at {mpath.relative_to(ROOT)}; freeze the split first")
    expected = json.loads(mpath.read_text(encoding="utf-8"))["digest"]
    if expected != digest:
        raise RunRefused(f"{dataset}/{split} digest mismatch: items do not match the manifest")


def run_bench(
    cfg: Mapping,
    items: Sequence[Mapping],
    *,
    mode: str = "core",
    out_dir: Path = RESULTS_DIR,
    provider_factory: ProviderFactory = default_provider_factory,
    bundle_path: Path | None = None,
    split_label: str | None = None,
    extra_tag: str = "",
) -> list[Path]:
    run = cfg["run"]
    seeds = list(run["seeds"])
    if len(seeds) < 3:
        raise RunRefused("at least 3 seeds (runs) per condition are required")
    for s in run.get("strategies", []):
        if s not in STRATEGIES:
            raise ValueError(f"unknown strategy {s}")
    for c in run.get("conditions", []):
        if c not in CONDITIONS:
            raise ValueError(f"unknown condition {c}")
    strong, pool = build_members(cfg, provider_factory)
    synthetic = is_synthetic(items) or any(m.provider.name == "fake" for m in [strong, *pool])
    out_dir = Path(out_dir)
    if synthetic and out_dir.resolve() == RESULTS_DIR.resolve():
        raise RunRefused("synthetic fixtures or the fake provider never write to benchmark/results")
    split = split_label or run["split"]
    digest = dataset_digest(items)
    if not synthetic:
        check_digest(run["dataset"], split, items, digest)
    bundle = (
        load_bundle(Path(bundle_path or ROOT / run["bundle"]))
        if (bundle_path or run.get("bundle"))
        else None
    )
    corpus = GENERIC_CORPUS.read_text(encoding="utf-8")
    prices = load_prices(ROOT / run["prices"]) if run.get("prices") else {}
    blocklist = BlockList.load(BLOCKED_DOMAINS)
    n_bins = int(run.get("ece_bins", 10))
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for v in _variants(cfg, mode):
        ctx = condition_context(v["condition"], bundle, v["glyphs"], corpus)
        rid = "__".join(
            x
            for x in [
                run["dataset"],
                split,
                mode,
                v["strategy"],
                v["condition"],
                f"k{v['k']}" if mode in {"adversarial", "glyph_ablation"} else "",
                f"minus-{v['ablated']}"
                if v.get("ablated")
                else ("full" if mode == "glyph_ablation" else ""),
                f"bundle-{bundle.version}" if bundle and mode == "learning_curve" else "",
                extra_tag,
            ]
            if x
        )
        log_path = out_dir / "logs" / f"{rid}.blocked.jsonl"
        gate = SourceGate(blocklist, BlockedHitLog(log_path), require_archive=True)
        runs = []
        for seed in seeds:
            members = with_adversaries(pool, v["k"], v.get("adversarial_mode") or "flip", seed)
            strong_s = (
                replace(strong, adversarial=v.get("adversarial_mode") or "flip")
                if v["strategy"] == "single_model" and v["k"] > 0
                else strong
            )
            session = Session(
                seed=seed,
                context=ctx,
                max_tokens=int(run.get("max_tokens", 512)),
                temperature=float(run.get("temperature", 0.0)),
            )
            rows = run_once(
                strategy=v["strategy"],
                items=items,
                session=session,
                strong=strong_s,
                pool=members,
                cfg=cfg,
                glyphs=v["glyphs"],
            )
            metrics = score_rows(rows, session.usage, prices, n_bins)
            runs.append({"seed": seed, "metrics": metrics, "predictions": rows})
        summary = {m: summarize([r["metrics"][m] for r in runs]) for m in METRIC_DIRECTIONS}
        result = {
            "result_id": rid,
            "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "bench_version": BENCH_VERSION,
            "synthetic": synthetic,
            "mode": mode,
            "strategy": v["strategy"],
            "condition": v["condition"],
            "glyphs": sorted(v["glyphs"]),
            "ablated_glyph": v.get("ablated"),
            "adversarial": {"k": v["k"], "n": len(pool), "mode": v.get("adversarial_mode")},
            "bundle": (
                {
                    "id": bundle.manifest["id"],
                    "version": bundle.version,
                    "max_context_tokens": bundle.max_context_tokens,
                }
                if bundle
                else None
            ),
            "context_bench_tokens": count_tokens(ctx),
            "dataset": {
                "id": run["dataset"],
                "split": split,
                "digest": digest,
                "n_items": len(items),
            },
            "scorer": {"version": SCORER_VERSION, "digest": scorer_digest()},
            "client_ref": run.get("client_ref"),
            "members": [
                {"id": m.id, "provider": m.provider.name, "model": m.model} for m in [strong, *pool]
            ],
            "seeds": seeds,
            "runs": runs,
            "summary": summary,
            "metric_directions": METRIC_DIRECTIONS,
            "blocked_hits_log": log_path.relative_to(out_dir).as_posix(),
            "blocked_hits": len(gate.log.entries),
        }
        path = out_dir / f"{rid}.json"
        path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        written.append(path)
    return written


def run_learning_curve(
    cfg: Mapping,
    dev_items: Sequence[Mapping],
    heldout_items: Sequence[Mapping],
    bundle_paths: Sequence[Path],
    **kw,
) -> list[Path]:
    """Condition (c) with henge_swarm and single_model for each bundle version on dev and
    held-out. The report pairs them to show held-out score by version and the dev gap."""
    lc = dict(cfg)
    lc["run"] = {
        **cfg["run"],
        "strategies": cfg["learning_curve"]["strategies"],
        "conditions": ["henge_bundle"],
    }
    out = []
    for bp in bundle_paths:
        for split, items in (("dev", dev_items), ("heldout", heldout_items)):
            out += run_bench(
                lc,
                items,
                mode="core",
                bundle_path=bp,
                split_label=split,
                extra_tag=f"lc-{load_bundle(bp).version}",
                **kw,
            )
    for p in out:
        d = json.loads(p.read_text(encoding="utf-8"))
        d["mode"] = "learning_curve"
        p.write_text(json.dumps(d, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out


def ingest_durability(
    log_paths: Sequence[Path],
    baseline_paths: Sequence[Path],
    *,
    dataset: str,
    strategy: str,
    disruption: str,
    out_dir: Path = RESULTS_DIR,
) -> Path:
    """Score Temporal run logs (one JSONL per run, at least 3) against no-kill baselines."""
    from henge_scorer import durability_metrics

    if len(log_paths) < 3:
        raise RunRefused("at least 3 disrupted run logs are required")
    if not baseline_paths:
        raise RunRefused("at least one baseline (no kill) log is required")

    def read(p: Path) -> list[dict]:
        return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x]

    runs = []
    for i, lp in enumerate(log_paths):
        bp = baseline_paths[i] if i < len(baseline_paths) else baseline_paths[-1]
        runs.append(
            {
                "log": Path(lp).name,
                "baseline": Path(bp).name,
                "metrics": durability_metrics(read(lp), read(bp)),
            }
        )
    keys = ("completion_rate", "duplicate_submissions", "added_latency_s")
    rid = f"{dataset}__durability__{strategy}__{disruption}"
    result = {
        "result_id": rid,
        "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "bench_version": BENCH_VERSION,
        "synthetic": False,
        "mode": "durability",
        "strategy": strategy,
        "condition": "n/a",
        "disruption": disruption,
        "dataset": {"id": dataset},
        "scorer": {"version": SCORER_VERSION, "digest": scorer_digest()},
        "runs": runs,
        "summary": {k: summarize([r["metrics"][k] for r in runs]) for k in keys},
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{rid}.json"
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
