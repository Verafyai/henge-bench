"""Regenerate the static leaderboard and the paper tables from benchmark/results/*.json only.

Nothing here accepts a hand-typed number. Synthetic results (fixtures or the fake provider) are
rejected. With no result files every table reads "No results yet."
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from henge_bench.paths import LEADERBOARD_HTML, LEADERBOARD_JSON, PAPER_DIR, RESULTS_DIR
from henge_scorer import drop_curve

NO_RESULTS = "No results yet."
NO_BENEFIT = "no measured benefit"
REQUIRED = ("result_id", "mode", "strategy", "condition", "dataset", "scorer", "runs", "summary")
TABLES = ("core", "adversarial", "glyph_ablation", "learning_curve", "durability")


class ReportError(RuntimeError):
    pass


def load_results(results_dir: Path = RESULTS_DIR, *, allow_synthetic: bool = False) -> list[dict]:
    out = []
    for p in sorted(Path(results_dir).glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        missing = [k for k in REQUIRED if k not in d]
        if missing:
            raise ReportError(f"{p.name}: missing keys {missing}")
        if d.get("synthetic") and not allow_synthetic:
            raise ReportError(f"{p.name}: synthetic result in results dir; remove it")
        out.append(d)
    return out


def fmt(s: Mapping | None, digits: int = 3) -> str:
    if not s or s.get("mean") is None:
        return "n/a"
    m = f"{s['mean']:.{digits}f}"
    sd = "" if s.get("std") is None else f" ± {s['std']:.{digits}f}"
    flag = " (fewer than 3 runs)" if s.get("insufficient_runs") else ""
    return f"{m}{sd} (n={s['n']}){flag}"


def _num(x: float | None, digits: int = 3) -> str:
    return "n/a" if x is None else f"{x:.{digits}f}"


def core_rows(results: Sequence[dict]) -> list[list[str]]:
    rows = []
    for r in sorted(
        (r for r in results if r["mode"] == "core"),
        key=lambda r: (r["dataset"]["id"], r["dataset"]["split"], r["strategy"], r["condition"]),
    ):
        s = r["summary"]
        rows.append(
            [
                r["dataset"]["id"],
                r["dataset"]["split"],
                r["strategy"],
                r["condition"],
                fmt(s["accuracy"]),
                fmt(s["brier"]),
                fmt(s["ece"]),
                fmt(s["cost_per_correct_usd"], 4),
            ]
        )
    return rows


def adversarial_rows(results: Sequence[dict]) -> list[list[str]]:
    groups: dict[tuple, dict[int, dict]] = {}
    for r in results:
        if r["mode"] != "adversarial":
            continue
        key = (
            r["dataset"]["id"],
            r["dataset"]["split"],
            r["strategy"],
            r["condition"],
            r["adversarial"]["mode"],
            r["adversarial"]["n"],
        )
        groups.setdefault(key, {})[r["adversarial"]["k"]] = r
    rows = []
    for key in sorted(groups):
        byk = groups[key]
        if 0 not in byk:
            continue
        curves = {}
        for metric, direction in (("accuracy", "higher_is_better"), ("brier", "lower_is_better")):
            vals = {k: [run["metrics"][metric] for run in res["runs"]] for k, res in byk.items()}
            curves[metric] = {row["k"]: row for row in drop_curve(vals, direction)}
        for k in sorted(byk):
            a, b = curves["accuracy"][k], curves["brier"][k]
            rows.append(
                [
                    *key[:4],
                    key[4],
                    f"{k}/{key[5]}",
                    fmt(a),
                    _num(a["drop"]),
                    fmt(b),
                    _num(b["drop"]),
                ]
            )
    return rows


def glyph_benefit(full: Mapping, ablated: Mapping) -> tuple[float | None, bool]:
    """Benefit of a Glyph = full minus ablated on accuracy (positive helps). It counts as
    measured only if it exceeds the larger of the two run spreads."""
    fm, am = full["accuracy"]["mean"], ablated["accuracy"]["mean"]
    if fm is None or am is None:
        return None, False
    delta = fm - am
    spreads = [x for x in (full["accuracy"]["std"], ablated["accuracy"]["std"]) if x is not None]
    if not spreads:
        return delta, False
    return delta, delta > max(spreads)


def glyph_rows(results: Sequence[dict]) -> list[list[str]]:
    groups: dict[tuple, dict] = {}
    for r in results:
        if r["mode"] != "glyph_ablation":
            continue
        key = (
            r["dataset"]["id"],
            r["dataset"]["split"],
            r["adversarial"]["k"],
            r["adversarial"]["n"],
        )
        groups.setdefault(key, {})[r.get("ablated_glyph")] = r
    rows = []
    for key in sorted(groups):
        g = groups[key]
        full = g.get(None)
        if not full:
            continue
        rows.append(
            [
                key[0],
                key[1],
                f"{key[2]}/{key[3]}",
                "full bundle",
                fmt(full["summary"]["accuracy"]),
                fmt(full["summary"]["brier"]),
                "",
                "",
            ]
        )
        for glyph in sorted(k for k in g if k):
            delta, measured = glyph_benefit(full["summary"], g[glyph]["summary"])
            rows.append(
                [
                    key[0],
                    key[1],
                    f"{key[2]}/{key[3]}",
                    f"minus {glyph}",
                    fmt(g[glyph]["summary"]["accuracy"]),
                    fmt(g[glyph]["summary"]["brier"]),
                    _num(delta),
                    "measured benefit" if measured else NO_BENEFIT,
                ]
            )
    return rows


def learning_rows(results: Sequence[dict]) -> list[list[str]]:
    groups: dict[tuple, dict] = {}
    for r in results:
        if r["mode"] != "learning_curve" or not r.get("bundle"):
            continue
        key = (r["dataset"]["id"], r["strategy"], r["bundle"]["version"])
        groups.setdefault(key, {})[r["dataset"]["split"]] = r
    rows = []
    for key in sorted(groups):
        g = groups[key]
        dev, held = g.get("dev"), g.get("heldout")
        gap = None
        if dev and held and dev["summary"]["accuracy"]["mean"] is not None:
            gap = dev["summary"]["accuracy"]["mean"] - held["summary"]["accuracy"]["mean"]
        rows.append(
            [
                *key,
                fmt(held["summary"]["accuracy"]) if held else "n/a",
                fmt(held["summary"]["brier"]) if held else "n/a",
                fmt(dev["summary"]["accuracy"]) if dev else "n/a",
                _num(gap),
            ]
        )
    return rows


def durability_rows(results: Sequence[dict]) -> list[list[str]]:
    rows = []
    for r in sorted(
        (r for r in results if r["mode"] == "durability"), key=lambda r: r["result_id"]
    ):
        s = r["summary"]
        rows.append(
            [
                r["dataset"]["id"],
                r["strategy"],
                r.get("disruption", ""),
                fmt(s["completion_rate"]),
                fmt(s["duplicate_submissions"], 1),
                fmt(s["added_latency_s"], 2),
            ]
        )
    return rows


HEADERS = {
    "core": [
        "Dataset",
        "Split",
        "Strategy",
        "Condition",
        "Accuracy",
        "Brier",
        "ECE",
        "Cost per correct (USD)",
    ],
    "adversarial": [
        "Dataset",
        "Split",
        "Strategy",
        "Condition",
        "Adversary",
        "k/N",
        "Accuracy",
        "Accuracy drop",
        "Brier",
        "Brier increase",
    ],
    "glyph_ablation": [
        "Dataset",
        "Split",
        "k/N",
        "Variant",
        "Accuracy",
        "Brier",
        "Benefit (accuracy)",
        "Label",
    ],
    "learning_curve": [
        "Dataset",
        "Strategy",
        "Bundle",
        "Held-out accuracy",
        "Held-out Brier",
        "Dev accuracy",
        "Dev minus held-out",
    ],
    "durability": [
        "Dataset",
        "Strategy",
        "Disruption",
        "Completion rate",
        "Duplicate submissions",
        "Added latency (s)",
    ],
}
BUILDERS = {
    "core": core_rows,
    "adversarial": adversarial_rows,
    "glyph_ablation": glyph_rows,
    "learning_curve": learning_rows,
    "durability": durability_rows,
}


def build_tables(results: Sequence[dict]) -> dict[str, list[list[str]]]:
    return {name: BUILDERS[name](results) for name in TABLES}


def markdown_table(name: str, rows: list[list[str]]) -> str:
    if not rows:
        return NO_RESULTS + "\n"
    h = HEADERS[name]
    lines = ["| " + " | ".join(h) + " |", "|" + "---|" * len(h)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def html_table(name: str, rows: list[list[str]]) -> str:
    if not rows:
        return f'<p class="empty">{NO_RESULTS}</p>'
    head = "".join(f"<th>{html.escape(c)}</th>" for c in HEADERS[name])
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in rows
    )
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    return f'<div class="scroll">{table}</div>'


TITLES = {
    "core": "Core experiment: conditions and baselines",
    "adversarial": "Adversarial members: score drop as k grows",
    "glyph_ablation": "Glyph ablations",
    "learning_curve": "Learning curve on held-out items",
    "durability": "Durability under node and worker kills",
}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Henge Bench Leaderboard</title>
<style>
:root {{ --bg: #fbfaf7; --fg: #1d1c1a; --muted: #6b6760; --line: #e2ded6; --accent: #3d5a4c; }}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{ --bg: #161615; --fg: #ecebe7; --muted: #a29e96;
    --line: #34322f; --accent: #9cc3ae; }}
}}
:root[data-theme="dark"] {{ --bg: #161615; --fg: #ecebe7; --muted: #a29e96; --line: #34322f;
  --accent: #9cc3ae; }}
body {{ background: var(--bg); color: var(--fg); margin: 0;
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width: 1100px; margin: 0 auto; padding: 32px 16px 64px; }}
h1 {{ font-size: 28px; margin: 0 0 4px; }}
h2 {{ font-size: 18px; margin: 32px 0 8px; color: var(--accent); }}
p {{ color: var(--muted); }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }}
th, td {{ text-align: left; padding: 6px 10px; border-bottom: 1px solid var(--line);
  white-space: nowrap; }}
th {{ font-weight: 600; }}
.empty {{ font-style: italic; }}
</style>
</head>
<body>
<main>
<h1>Henge Bench Leaderboard</h1>
<p>Generated by scripts/run-bench from benchmark/results/*.json only. {count}</p>
{sections}
</main>
</body>
</html>
"""


def render_html(tables: Mapping[str, list[list[str]]], n_results: int) -> str:
    count = NO_RESULTS if n_results == 0 else f"{n_results} result files."
    sections = "\n".join(
        f"<h2>{html.escape(TITLES[n])}</h2>\n{html_table(n, tables[n])}" for n in TABLES
    )
    return PAGE.format(count=count, sections=sections)


_MARKER = re.compile(
    r"(<!-- BEGIN GENERATED TABLE: (?P<name>[a-z_]+) -->\n).*?(<!-- END GENERATED TABLE -->)",
    re.DOTALL,
)


def fill_paper(paper_text: str, tables: Mapping[str, list[list[str]]]) -> str:
    def sub(m: re.Match) -> str:
        return m.group(1) + markdown_table(m.group("name"), tables[m.group("name")]) + m.group(3)

    return _MARKER.sub(sub, paper_text)


def regenerate(
    results_dir: Path = RESULTS_DIR,
    *,
    html_path: Path = LEADERBOARD_HTML,
    json_path: Path = LEADERBOARD_JSON,
    paper_dir: Path = PAPER_DIR,
    allow_synthetic: bool = False,
) -> dict:
    results = load_results(results_dir, allow_synthetic=allow_synthetic)
    tables = build_tables(results)
    html_path.write_text(render_html(tables, len(results)), encoding="utf-8")
    json_path.write_text(
        json.dumps(
            {
                "n_results": len(results),
                "status": NO_RESULTS if not results else "ok",
                "headers": HEADERS,
                "tables": tables,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    tdir = paper_dir / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        (tdir / f"{name}.md").write_text(markdown_table(name, tables[name]), encoding="utf-8")
    paper = paper_dir / "paper.md"
    if paper.exists():
        paper.write_text(fill_paper(paper.read_text(encoding="utf-8"), tables), encoding="utf-8")
    return tables
