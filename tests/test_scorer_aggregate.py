import pytest

from henge_scorer import SCORER_VERSION, drop_curve, summarize
from henge_scorer.digest import dataset_digest, scorer_digest, tree_digest


def test_summarize_mean_and_sample_std():
    s = summarize([1.0, 2.0, 3.0])
    assert s["mean"] == 2.0 and s["std"] == pytest.approx(1.0)
    assert s["min"] == 1.0 and s["max"] == 3.0 and not s["insufficient_runs"]


def test_summarize_flags_fewer_than_three_runs_and_missing():
    s = summarize([0.5, None])
    assert s["n"] == 1 and s["std"] is None and s["insufficient_runs"] and s["missing"] == 1
    assert summarize([])["mean"] is None


def test_drop_curve_orientation():
    acc = drop_curve(
        {0: [0.8, 0.8, 0.8], 1: [0.7, 0.7, 0.7], 2: [0.5, 0.6, 0.7]}, "higher_is_better"
    )
    assert [r["k"] for r in acc] == [0, 1, 2]
    assert acc[0]["drop"] == 0
    assert acc[1]["drop"] == pytest.approx(0.1) and acc[2]["drop"] == pytest.approx(0.2)
    br = drop_curve({0: [0.2] * 3, 1: [0.3] * 3}, "lower_is_better")
    assert br[1]["drop"] == pytest.approx(0.1)
    with pytest.raises(ValueError):
        drop_curve({1: [0.1]}, "higher_is_better")


def test_dataset_digest_is_order_independent_and_sensitive():
    a = [{"id": "x", "v": 1}, {"id": "y", "v": 2}]
    assert dataset_digest(a) == dataset_digest(list(reversed(a)))
    assert dataset_digest(a) != dataset_digest([{"id": "x", "v": 1}, {"id": "y", "v": 3}])
    assert dataset_digest(a).startswith("sha256-")
    with pytest.raises(ValueError):
        dataset_digest([{"id": "x"}, {"id": "x"}])


def test_scorer_is_versioned_and_digest_stable(tmp_path):
    assert SCORER_VERSION.count(".") == 2
    assert scorer_digest() == scorer_digest()
    (tmp_path / "a.txt").write_text("1")
    d1 = tree_digest(tmp_path)
    (tmp_path / "a.txt").write_text("2")
    assert tree_digest(tmp_path) != d1
