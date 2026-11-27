"""Durability metrics from run logs (node or worker killed mid-run).

A run log is a sequence of events (JSONL), each with:
  ts (float seconds), event, item_id, and for "submitted" a member_id.
Events: scheduled, submitted, completed, node_killed, worker_killed.

- completion_rate: items with a completed event / items with a scheduled event.
- duplicate_submissions: submissions beyond the first per (item_id, member_id).
- added_latency_s: mean item latency (first scheduled to first completed, completed items only)
  in the disrupted run minus the same mean in a baseline run without kills.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping

EVENTS = {"scheduled", "submitted", "completed", "node_killed", "worker_killed"}


def _validate(events: Iterable[Mapping]) -> list[Mapping]:
    out = []
    for e in events:
        if e.get("event") not in EVENTS:
            raise ValueError(f"unknown event: {e.get('event')!r}")
        if e["event"] in {"scheduled", "submitted", "completed"} and not e.get("item_id"):
            raise ValueError(f"{e['event']} event without item_id")
        if e["event"] == "submitted" and not e.get("member_id"):
            raise ValueError("submitted event without member_id")
        float(e["ts"])
        out.append(e)
    return out


def item_latencies(events: Iterable[Mapping]) -> dict[str, float]:
    sched: dict[str, float] = {}
    done: dict[str, float] = {}
    for e in _validate(events):
        ts = float(e["ts"])
        if e["event"] == "scheduled":
            sched[e["item_id"]] = min(ts, sched.get(e["item_id"], ts))
        elif e["event"] == "completed":
            done[e["item_id"]] = min(ts, done.get(e["item_id"], ts))
    return {i: done[i] - sched[i] for i in done if i in sched}


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def durability_metrics(
    events: Iterable[Mapping], baseline_events: Iterable[Mapping] | None = None
) -> dict:
    events = _validate(events)
    scheduled = {e["item_id"] for e in events if e["event"] == "scheduled"}
    completed = {e["item_id"] for e in events if e["event"] == "completed"} & scheduled
    subs = Counter((e["item_id"], e["member_id"]) for e in events if e["event"] == "submitted")
    duplicates = sum(c - 1 for c in subs.values() if c > 1)
    kills = sum(1 for e in events if e["event"] in {"node_killed", "worker_killed"})
    lat = _mean(list(item_latencies(events).values()))
    added = None
    if baseline_events is not None:
        base = _mean(list(item_latencies(baseline_events).values()))
        if lat is not None and base is not None:
            added = lat - base
    return {
        "completion_rate": (len(completed) / len(scheduled)) if scheduled else None,
        "items_scheduled": len(scheduled),
        "items_completed": len(completed),
        "duplicate_submissions": duplicates,
        "total_submissions": sum(subs.values()),
        "kills": kills,
        "mean_latency_s": lat,
        "added_latency_s": added,
    }
