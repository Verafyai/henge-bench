import pytest

from henge_scorer import UsageRecord, cost_per_correct, durability_metrics


def test_cost_per_correct_metered():
    recs = [UsageRecord("p", "m", 10, 5, 0.25), UsageRecord("p", "m", 10, 5, 0.75)]
    out = cost_per_correct(recs, 4)
    assert out["value"] == pytest.approx(0.25) and out["total_usd"] == pytest.approx(1.0)


def test_cost_per_correct_price_table_and_unpriced():
    recs = [UsageRecord("p", "m", 1_000_000, 500_000)]
    prices = {"p/m": {"input_per_mtok": 2.0, "output_per_mtok": 4.0}}
    assert cost_per_correct(recs, 2, prices)["value"] == pytest.approx(2.0)
    out = cost_per_correct(recs, 2)
    assert out["value"] is None and "unpriced" in out["reason"]


def test_cost_per_correct_zero_correct():
    out = cost_per_correct([UsageRecord("p", "m", 1, 1, 0.1)], 0)
    assert out["value"] is None and out["reason"] == "no correct answers"


def _ev(ts, event, item=None, member=None):
    d = {"ts": ts, "event": event}
    if item:
        d["item_id"] = item
    if member:
        d["member_id"] = member
    return d


def test_durability_metrics():
    baseline = [
        _ev(0, "scheduled", "a"),
        _ev(10, "completed", "a"),
        _ev(0, "scheduled", "b"),
        _ev(20, "completed", "b"),
    ]
    run = [
        _ev(0, "scheduled", "a"),
        _ev(1, "submitted", "a", "n1"),
        _ev(2, "node_killed"),
        _ev(5, "submitted", "a", "n1"),
        _ev(5, "submitted", "a", "n1"),
        _ev(30, "completed", "a"),
        _ev(0, "scheduled", "b"),
        _ev(3, "worker_killed"),
        _ev(40, "completed", "b"),
        _ev(0, "scheduled", "c"),
        _ev(4, "submitted", "c", "n2"),
    ]
    m = durability_metrics(run, baseline)
    assert m["completion_rate"] == pytest.approx(2 / 3)
    assert m["duplicate_submissions"] == 2
    assert m["kills"] == 2
    assert m["mean_latency_s"] == pytest.approx(35.0)
    assert m["added_latency_s"] == pytest.approx(20.0)


def test_durability_rejects_bad_events():
    with pytest.raises(ValueError):
        durability_metrics([{"ts": 0, "event": "exploded", "item_id": "a"}])
    with pytest.raises(ValueError):
        durability_metrics([{"ts": 0, "event": "submitted", "item_id": "a"}])
