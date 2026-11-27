import json

from henge_bench.cli import main

from .conftest import FIX


def test_run_without_dataset_explains(capsys):
    assert main(["run"]) == 2
    assert "eval/tasks/README.md" in capsys.readouterr().out


def test_freeze_refuses_synthetic(tmp_path, capsys):
    rc = main(
        [
            "freeze",
            "--items",
            str(FIX / "synthetic" / "forecast.jsonl"),
            "--dataset",
            "x",
            "--family",
            "forecasting-resolved",
            "--private-out",
            str(tmp_path),
        ]
    )
    assert rc == 2 and "synthetic" in capsys.readouterr().out


def test_lint_learnings_cli(capsys):
    rc = main(
        [
            "lint-learnings",
            "--bundle",
            str(FIX / "bundle-synthetic"),
            "--heldout",
            str(FIX / "synthetic" / "forecast.jsonl"),
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0 and "0 finding(s)" in out


def test_audit_sample_is_deterministic(tmp_path, capsys):
    res = {
        "result_id": "r",
        "runs": [
            {
                "seed": s,
                "predictions": [
                    {"item_id": f"i{i}", "p": 0.7, "pred": None, "y": True, "correct": True}
                    for i in range(30)
                ],
            }
            for s in (1, 2, 3)
        ],
    }
    p = tmp_path / "r.json"
    p.write_text(json.dumps(res))
    main(["audit-sample", "--result", str(p)])
    a = capsys.readouterr().out
    main(["audit-sample", "--result", str(p)])
    b = capsys.readouterr().out
    assert a == b and len(a.strip().splitlines()) == 21


def test_check_docs_passes():
    assert main(["check-docs"]) == 0
