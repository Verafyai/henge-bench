import json

import pytest

from henge_bench import report
from henge_bench.cli import find_dashes
from henge_bench.paths import LEADERBOARD_HTML, LEADERBOARD_JSON, RESULTS_DIR, ROOT
from henge_bench.runner import RunRefused, ingest_durability, run_bench, run_learning_curve

from .conftest import FIX


def _run(cfg, items, factory, tmp_path, mode="core"):
    return run_bench(cfg, items, mode=mode, out_dir=tmp_path, provider_factory=factory(items))


def test_core_grid_writes_results_with_three_runs(
    fixture_cfg, forecast_items, factory_for, tmp_path
):
    paths = _run(fixture_cfg, forecast_items, factory_for, tmp_path)
    assert len(paths) == 4 * 3
    d = json.loads(paths[0].read_text())
    assert d["synthetic"] is True and len(d["runs"]) == 3
    assert d["summary"]["accuracy"]["n"] == 3
    assert d["scorer"]["version"] and d["scorer"]["digest"].startswith("sha256-")
    assert (tmp_path / d["blocked_hits_log"]).exists()
    by = {
        (json.loads(p.read_text())["strategy"], json.loads(p.read_text())["condition"]): json.loads(
            p.read_text()
        )
        for p in paths
    }
    b = by[("single_model", "generic_context_equal_length")]["context_bench_tokens"]
    c = by[("single_model", "henge_bundle")]["context_bench_tokens"]
    assert b == c > 0 and by[("single_model", "no_context")]["context_bench_tokens"] == 0


def test_runs_are_deterministic(fixture_cfg, factcheck_items, factory_for, tmp_path):
    a = _run(fixture_cfg, factcheck_items, factory_for, tmp_path / "a")
    b = _run(fixture_cfg, factcheck_items, factory_for, tmp_path / "b")
    for pa, pb in zip(a, b, strict=True):
        ra, rb = json.loads(pa.read_text()), json.loads(pb.read_text())
        assert ra["summary"] == rb["summary"]


def test_synthetic_never_writes_to_results_dir(fixture_cfg, forecast_items, factory_for):
    with pytest.raises(RunRefused):
        run_bench(
            fixture_cfg,
            forecast_items,
            out_dir=RESULTS_DIR,
            provider_factory=factory_for(forecast_items),
        )


def test_refuses_fewer_than_three_seeds_and_tbd_models(
    fixture_cfg, forecast_items, factory_for, tmp_path
):
    cfg = {**fixture_cfg, "run": {**fixture_cfg["run"], "seeds": [1, 2]}}
    with pytest.raises(RunRefused):
        _run(cfg, forecast_items, factory_for, tmp_path)
    from henge_bench.runner import load_config

    real = load_config(ROOT / "config" / "bench.toml")
    with pytest.raises(RunRefused, match="TBD"):
        _run(real, forecast_items, factory_for, tmp_path)


def test_adversarial_mode_drop_curve(fixture_cfg, forecast_items, factory_for, tmp_path):
    paths = _run(fixture_cfg, forecast_items, factory_for, tmp_path, mode="adversarial")
    assert len(paths) == 3 * 3
    rows = report.adversarial_rows(report.load_results(tmp_path, allow_synthetic=True))
    assert len(rows) == 9
    single = [r for r in rows if r[2] == "single_model"]
    assert float(single[1][7]) > 0  # a flipped single model is worse


def test_glyph_ablation_mode(fixture_cfg, forecast_items, factory_for, tmp_path):
    paths = _run(fixture_cfg, forecast_items, factory_for, tmp_path, mode="glyph_ablation")
    assert len(paths) == 2 * 5
    results = report.load_results(tmp_path, allow_synthetic=True)
    rows = report.glyph_rows(results)
    labels = [r[7] for r in rows if r[3].startswith("minus")]
    assert len(labels) == 8
    assert all(x in {"measured benefit", report.NO_BENEFIT} for x in labels)


def test_glyph_benefit_rule():
    full = {"accuracy": {"mean": 0.8, "std": 0.01}}
    assert report.glyph_benefit(full, {"accuracy": {"mean": 0.7, "std": 0.02}})[1]
    assert not report.glyph_benefit(full, {"accuracy": {"mean": 0.79, "std": 0.02}})[1]
    assert not report.glyph_benefit(full, {"accuracy": {"mean": 0.9, "std": 0.02}})[1]


def test_learning_curve(fixture_cfg, forecast_items, factory_for, tmp_path):
    dev, held = forecast_items[:4], forecast_items[4:]
    paths = run_learning_curve(
        fixture_cfg,
        dev,
        held,
        [FIX / "bundle-synthetic"],
        out_dir=tmp_path,
        provider_factory=factory_for(forecast_items),
    )
    assert len(paths) == 4
    rows = report.learning_rows(report.load_results(tmp_path, allow_synthetic=True))
    assert len(rows) == 2 and all(r[2] == "0.0.1" for r in rows)


def test_durability_ingest(tmp_path):
    logs = []
    for i in range(3):
        p = tmp_path / f"run{i}.jsonl"
        p.write_text(
            "\n".join(
                json.dumps(e)
                for e in [
                    {"ts": 0, "event": "scheduled", "item_id": "a"},
                    {"ts": 1, "event": "node_killed"},
                    {"ts": 10 + i, "event": "completed", "item_id": "a"},
                ]
            )
        )
        logs.append(p)
    base = tmp_path / "base.jsonl"
    base.write_text(
        "\n".join(
            json.dumps(e)
            for e in [
                {"ts": 0, "event": "scheduled", "item_id": "a"},
                {"ts": 5, "event": "completed", "item_id": "a"},
            ]
        )
    )
    out = ingest_durability(
        logs,
        [base],
        dataset="fixture",
        strategy="henge_swarm",
        disruption="node_kill",
        out_dir=tmp_path / "r",
    )
    d = json.loads(out.read_text())
    assert d["summary"]["added_latency_s"]["mean"] == pytest.approx(6.0)
    assert d["summary"]["completion_rate"]["mean"] == 1.0
    with pytest.raises(RunRefused):
        ingest_durability(
            logs[:2], [base], dataset="f", strategy="s", disruption="d", out_dir=tmp_path
        )


def test_report_empty_says_no_results(tmp_path):
    (tmp_path / "paper").mkdir()
    (tmp_path / "paper" / "paper.md").write_text(
        "x\n<!-- BEGIN GENERATED TABLE: core -->\nold\n<!-- END GENERATED TABLE -->\n"
    )
    report.regenerate(
        tmp_path / "none",
        html_path=tmp_path / "i.html",
        json_path=tmp_path / "l.json",
        paper_dir=tmp_path / "paper",
    )
    assert report.NO_RESULTS in (tmp_path / "i.html").read_text()
    assert "old" not in (tmp_path / "paper" / "paper.md").read_text()
    assert report.NO_RESULTS in (tmp_path / "paper" / "tables" / "core.md").read_text()


def test_report_from_results_and_rejects_synthetic(
    fixture_cfg, forecast_items, factory_for, tmp_path
):
    _run(fixture_cfg, forecast_items, factory_for, tmp_path / "res")
    with pytest.raises(report.ReportError):
        report.load_results(tmp_path / "res")
    tables = report.build_tables(report.load_results(tmp_path / "res", allow_synthetic=True))
    assert len(tables["core"]) == 12
    page = report.render_html(tables, 12)
    assert "single_model" in page and report.NO_RESULTS not in page.split("Core")[0]


def test_committed_leaderboard_matches_results_dir():
    has_results = any(RESULTS_DIR.glob("*.json"))
    html = LEADERBOARD_HTML.read_text()
    lb = json.loads(LEADERBOARD_JSON.read_text())
    if not has_results:
        assert report.NO_RESULTS in html and lb["n_results"] == 0
    tables = report.build_tables(report.load_results())
    assert lb["tables"] == json.loads(json.dumps(tables))


def test_paper_tables_are_generated_not_hand_typed():
    paper = (ROOT / "paper" / "paper.md").read_text()
    tables = report.build_tables(report.load_results())
    assert report.fill_paper(paper, tables) == paper
    for name in report.TABLES:
        assert f"<!-- BEGIN GENERATED TABLE: {name} -->" in paper


def test_no_em_or_en_dashes_in_docs():
    assert find_dashes() == []
