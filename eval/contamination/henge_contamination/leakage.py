"""Held-out answer leakage linter (spec 10.4 and .henge 6.4 learnings.forbidden).

Learnings are trained on dev only and must generalize. This linter flags any learning whose
text references a held-out item: its id, its answer text, or its question or claim text.

Matching on normalized text (lowercase, punctuation removed, whitespace collapsed):
- id: the item id appears as a whole token sequence in the learning.
- containment: share of the target's content tokens (stopwords removed) present in the
  learning >= containment_threshold, for targets with at least min_content_tokens.
- fuzzy: best difflib ratio between the target and any window of the learning of the same
  token length >= ratio_threshold.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "of",
        "to",
        "in",
        "on",
        "at",
        "by",
        "for",
        "with",
        "from",
        "as",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "will",
        "would",
        "should",
        "could",
        "can",
        "may",
        "might",
        "do",
        "does",
        "did",
        "not",
        "no",
        "yes",
        "than",
        "then",
        "so",
        "such",
        "there",
        "their",
        "they",
        "he",
        "she",
        "we",
        "you",
        "i",
        "his",
        "her",
        "our",
        "your",
        "which",
        "who",
        "whom",
        "what",
        "when",
        "where",
        "why",
        "how",
    ]
)


def normalize(text: str) -> list[str]:
    return re.sub(r"[^\w\s]", " ", text.lower()).split()


@dataclass(frozen=True)
class LeakageFinding:
    learning_id: str
    item_id: str
    field: str
    method: str
    score: float


def _fuzzy(target: list[str], learning: list[str]) -> float:
    if not target or not learning:
        return 0.0
    t = " ".join(target)
    w = len(target)
    if len(learning) <= w:
        return SequenceMatcher(None, t, " ".join(learning)).ratio()
    best = 0.0
    for i in range(len(learning) - w + 1):
        r = SequenceMatcher(None, t, " ".join(learning[i : i + w])).ratio()
        if r > best:
            best = r
    return best


def _contains_seq(hay: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return n > 0 and any(hay[i : i + n] == needle for i in range(len(hay) - n + 1))


def lint_learnings(
    learnings: Iterable[Mapping],
    heldout_items: Iterable[Mapping],
    *,
    ratio_threshold: float = 0.85,
    containment_threshold: float = 0.8,
    min_content_tokens: int = 3,
) -> list[LeakageFinding]:
    items = list(heldout_items)
    findings: list[LeakageFinding] = []
    for lr in learnings:
        lid = str(lr.get("id", "?"))
        ltoks = normalize(str(lr.get("statement", "")) + " " + str(lr.get("evidence", "")))
        lset = set(ltoks)
        for it in items:
            iid = str(it["id"])
            if _contains_seq(ltoks, normalize(iid)):
                findings.append(LeakageFinding(lid, iid, "id", "id", 1.0))
                continue
            targets = {
                "answer_text": (it.get("answer") or {}).get("answer_text", ""),
                "question": it.get("question", ""),
                "claim": it.get("claim", ""),
            }
            for field, text in targets.items():
                ttoks = normalize(text or "")
                content = [t for t in ttoks if t not in STOPWORDS]
                if len(content) < min_content_tokens:
                    continue
                cont = sum(1 for t in content if t in lset) / len(content)
                if cont >= containment_threshold:
                    findings.append(LeakageFinding(lid, iid, field, "containment", cont))
                    break
                ratio = _fuzzy(ttoks, ltoks)
                if ratio >= ratio_threshold:
                    findings.append(LeakageFinding(lid, iid, field, "fuzzy", ratio))
                    break
    return findings
