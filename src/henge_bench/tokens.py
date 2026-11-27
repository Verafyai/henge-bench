"""Bench tokens: a deterministic, provider-independent token unit.

Conditions (b) and (c) are matched in bench tokens (word runs and single punctuation marks).
Provider-reported input tokens are recorded per call so the match can be checked against each
provider's own tokenizer after a run.
"""

from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text)


def count_tokens(text: str) -> int:
    return sum(1 for _ in _TOKEN_RE.finditer(text))


def truncate_to_tokens(text: str, max_tokens: int) -> str:
    if max_tokens <= 0:
        return ""
    for i, m in enumerate(_TOKEN_RE.finditer(text)):
        if i == max_tokens - 1:
            return text[: m.end()]
    return text


def match_length(target_tokens: int, corpus: str) -> str:
    """Return text drawn from corpus (repeated if needed) with exactly target_tokens tokens."""
    if target_tokens <= 0:
        return ""
    per = count_tokens(corpus)
    if per == 0:
        raise ValueError("generic corpus has no tokens")
    reps = -(-target_tokens // per)
    text = "\n\n".join([corpus.strip()] * reps)
    out = truncate_to_tokens(text, target_tokens)
    assert count_tokens(out) == target_tokens
    return out
