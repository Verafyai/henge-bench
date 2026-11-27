import json

import jsonschema
import pytest

from henge_bench.tasks import (
    SYNTHETIC_LABEL,
    assign_split,
    item_prompt,
    load_items,
    make_splits,
    parse_answer,
    public_view,
    render_answer,
    validate_item,
)
from henge_bench.tokens import count_tokens, match_length, truncate_to_tokens


def test_fixtures_validate_and_are_labeled(forecast_items, factcheck_items):
    for it in forecast_items + factcheck_items:
        assert it["synthetic"] is True and it["synthetic_note"] == SYNTHETIC_LABEL


def test_schema_rejects_unlabeled_synthetic_and_missing_blocked_urls(factcheck_items):
    bad = dict(factcheck_items[0])
    del bad["synthetic_note"]
    with pytest.raises(jsonschema.ValidationError):
        validate_item(bad)
    bad = dict(factcheck_items[0], blocked_urls=[])
    with pytest.raises(jsonschema.ValidationError):
        validate_item(bad)


def test_duplicate_ids_rejected(tmp_path, forecast_items):
    p = tmp_path / "d.jsonl"
    p.write_text("\n".join(json.dumps(forecast_items[0]) for _ in range(2)))
    with pytest.raises(ValueError):
        load_items(p)


def test_prompt_never_contains_answer(forecast_items, factcheck_items):
    for it in forecast_items + factcheck_items:
        assert "answer" not in public_view(it) and "blocked_urls" not in public_view(it)
        assert it["answer"]["answer_text"] not in item_prompt(it)


def test_parse_answer():
    assert parse_answer("forecast", 'Sure. {"p_yes": 0.7, "rationale": "x"} done').p == 0.7
    assert not parse_answer("forecast", '{"p_yes": 1.7}').ok
    assert not parse_answer("forecast", "no json here").ok
    fc = parse_answer("factcheck", '{"verdict": "false", "confidence": 0.9}')
    assert fc.p == pytest.approx(0.1)
    assert not parse_answer("factcheck", '{"verdict": "mostly", "confidence": 0.9}').ok
    assert parse_answer("factcheck", render_answer("factcheck", 0.2, "r")).p == pytest.approx(0.2)


def test_splits_deterministic_with_digests(forecast_items):
    ratios = {"dev": 0.4, "test": 0.3, "heldout": 0.3}
    a = make_splits(forecast_items, "salt", ratios)
    b = make_splits(list(reversed(forecast_items)), "salt", ratios)
    assert {k: v["manifest"] for k, v in a.items()} == {k: v["manifest"] for k, v in b.items()}
    assert sum(v["manifest"]["count"] for v in a.values()) == len(forecast_items)
    assert "ids" not in a["heldout"]["manifest"]
    assert assign_split("x", "s1", ratios) == assign_split("x", "s1", ratios)
    with pytest.raises(ValueError):
        assign_split("x", "s", {"dev": 0.5})


def test_tokens_truncate():
    assert count_tokens("Hello, world!") == 4
    assert truncate_to_tokens("one two three", 2) == "one two"
    assert truncate_to_tokens("one two", 0) == ""
    assert truncate_to_tokens("one two", 10) == "one two"


def test_length_matcher_exact_for_many_targets():
    corpus = "Plain generic text, with punctuation; and words."
    for n in range(0, 300, 7):
        assert count_tokens(match_length(n, corpus)) == n
    with pytest.raises(ValueError):
        match_length(5, "   ")
