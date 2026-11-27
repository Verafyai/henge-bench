import json
from datetime import date

from henge_bench.paths import BLOCKED_DOMAINS
from henge_contamination import BlockedHitLog, BlockList, SourceGate, lint_learnings
from henge_contamination.sources import unwrap_archive_url

BL = BlockList.parse("""
# comment
snopes.com
https://www.reuters.com/fact-check   # path prefix rule
""")


def test_unwrap_archive():
    inner, d = unwrap_archive_url("https://web.archive.org/web/20190302120000/https://ex.org/a")
    assert inner == "https://ex.org/a" and d == date(2019, 3, 2)
    inner, d = unwrap_archive_url("https://web.archive.org/web/20190302id_/ex.org/a")
    assert inner == "http://ex.org/a" and d == date(2019, 3, 2)
    assert unwrap_archive_url("https://ex.org/a") == ("https://ex.org/a", None)


def test_blocklist_domain_subdomain_and_path_prefix():
    assert BL.match("https://www.snopes.com/fact-check/x")
    assert BL.match("https://media.snopes.com/x")
    assert not BL.match("https://notsnopes.com/x")
    assert BL.match("https://www.reuters.com/fact-check/abc")
    assert not BL.match("https://www.reuters.com/world/abc")
    assert not BL.match("https://www.reuters.com/fact-checking-is-other")


def test_shipped_blocklist_parses():
    bl = BlockList.load(BLOCKED_DOMAINS)
    assert len(bl.rules) > 0


def _gate(tmp_path, require_archive=True):
    log = BlockedHitLog(tmp_path / "hits.jsonl")
    return SourceGate(BL, log, require_archive=require_archive), log


def test_cutoff_filter_uses_snapshot_date(tmp_path):
    gate, log = _gate(tmp_path)
    cut = date(2020, 1, 1)
    ok = gate.check(
        item_id="i", url="https://web.archive.org/web/20191231000000/https://ex.org", cutoff=cut
    )
    assert ok.allowed
    late = gate.check(
        item_id="i",
        url="https://web.archive.org/web/20200101000000/https://ex.org",
        cutoff=cut,
        published_at=date(2019, 1, 1),
    )
    assert not late.allowed and late.reason == "after_cutoff"
    live = gate.check(item_id="i", url="https://ex.org", cutoff=cut, published_at=date(2019, 1, 1))
    assert live.reason == "not_archive_snapshot"
    assert len(log.entries) == 2


def test_undated_and_published_dates_without_archive_requirement(tmp_path):
    gate, log = _gate(tmp_path, require_archive=False)
    cut = date(2020, 1, 1)
    assert gate.check(item_id="i", url="https://ex.org", cutoff=cut).reason == "undated"
    assert gate.check(
        item_id="i", url="https://ex.org", cutoff=cut, published_at=date(2019, 6, 1)
    ).allowed


def test_every_blocked_hit_is_logged(tmp_path):
    gate, log = _gate(tmp_path, require_archive=False)
    cut = date(2030, 1, 1)
    urls = [
        "https://www.snopes.com/fact-check/claim",
        "https://web.archive.org/web/20190101000000/https://www.snopes.com/fact-check/claim",
        "https://www.reuters.com/fact-check/xyz",
        "https://item-publisher.example/check/42/",
    ]
    for u in urls:
        d = gate.check(
            item_id="c1",
            url=u,
            cutoff=cut,
            published_at=date(2019, 1, 1),
            item_blocked_urls=["https://item-publisher.example/check/42"],
            run_id="r",
            member_id="m",
        )
        assert not d.allowed
    lines = (tmp_path / "hits.jsonl").read_text().splitlines()
    assert len(lines) == 4 == len(log.entries)
    reasons = [json.loads(x)["reason"] for x in lines]
    assert reasons[3] == "blocked_item_url"
    assert reasons[0].startswith("blocked_domain:")
    assert json.loads(lines[1])["inner_url"].startswith("https://www.snopes.com")


HELD = [
    {
        "id": "rf-000123",
        "question": "Will the fixture river flood the valley town this spring?",
        "answer": {"answer_text": "The river flooded the valley town in April."},
    },
    {
        "id": "cl-000777",
        "claim": "Fixture mayor said the bridge cost twelve fixture coins.",
        "answer": {"answer_text": "False: the bridge cost was never stated by the mayor."},
    },
]


def test_leakage_linter_flags_id_exact_and_fuzzy():
    learnings = [
        {"id": "L1", "statement": "Remember rf-000123 resolved yes."},
        {"id": "L2", "statement": "Note: the river flooded the valley town in april."},
        {"id": "L3", "statement": "Teh rivr floded the valley towns in April, keep in mind."},
        {"id": "L4", "statement": "Prefer base rates over vivid anecdotes when forecasting."},
        {"id": "L5", "statement": "The fixture mayor said the bridge cost twelve fixture coins."},
    ]
    findings = lint_learnings(learnings, HELD)
    by = {f.learning_id: f for f in findings}
    assert by["L1"].method == "id"
    assert by["L2"].field == "answer_text"
    assert "L3" in by
    assert "L4" not in by
    assert by["L5"].field == "claim"


def test_leakage_linter_clean_set_passes():
    learnings = [{"id": "L", "statement": "Check whether the resolution source is primary."}]
    assert lint_learnings(learnings, HELD) == []
