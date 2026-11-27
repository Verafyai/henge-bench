"""Context for the three core conditions (spec 10.2).

(a) no_context: empty.
(b) generic_context_equal_length: generic text with exactly as many bench tokens as (c).
(c) henge_bundle: active strategies (Strategy Glyph) plus dev-trained learnings (Learnings
    Glyph) from a .henge bundle, capped at learnings.max_context_tokens.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import yaml

from henge_bench.tokens import count_tokens, match_length, truncate_to_tokens

CONDITIONS = ("no_context", "generic_context_equal_length", "henge_bundle")
CONTEXT_GLYPHS = ("strategy", "learnings")


@dataclass(frozen=True)
class Bundle:
    root: Path
    manifest: dict

    @property
    def version(self) -> str:
        return str(self.manifest["version"])

    @property
    def max_context_tokens(self) -> int:
        return int(self.manifest["learnings"]["max_context_tokens"])

    def strategies_text(self) -> list[tuple[str, str]]:
        out = []
        for s in self.manifest.get("strategies", []):
            if s.get("status") == "active":
                out.append((s["id"], (self.root / s["path"]).read_text(encoding="utf-8").strip()))
        return out

    def learnings(self) -> list[dict]:
        ldir = self.root / self.manifest["learnings"]["path"]
        rows = []
        if ldir.is_dir():
            for f in sorted(ldir.glob("*.jsonl")):
                for line in f.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        rows.append(json.loads(line))
        for r in rows:
            if r.get("source_split") != "dev":
                raise ValueError(
                    f"learning {r.get('id')} has source_split={r.get('source_split')!r}; "
                    "learnings may only be trained on dev (spec 10.4)"
                )
        return rows


def load_bundle(path: Path) -> Bundle:
    root = Path(path)
    manifest = yaml.safe_load((root / "henge.yaml").read_text(encoding="utf-8"))
    return Bundle(root, manifest)


def bundle_context(bundle: Bundle, glyphs: frozenset[str] | set[str]) -> str:
    parts = [f"Henge bundle {bundle.manifest['id']} version {bundle.version}."]
    if "strategy" in glyphs:
        for sid, text in bundle.strategies_text():
            parts.append(f"Strategy {sid}:\n{text}")
    if "learnings" in glyphs:
        ls = bundle.learnings()
        if ls:
            parts.append("Learnings:\n" + "\n".join(f"- {r['statement']}" for r in ls))
    return truncate_to_tokens("\n\n".join(parts), bundle.max_context_tokens)


def condition_context(
    condition: str, bundle: Bundle | None, glyphs: frozenset[str] | set[str], corpus: str
) -> str:
    if condition == "no_context":
        return ""
    if bundle is None:
        raise ValueError(f"condition {condition} needs a bundle")
    c = bundle_context(bundle, glyphs)
    if condition == "henge_bundle":
        return c
    if condition == "generic_context_equal_length":
        return match_length(count_tokens(c), corpus)
    raise ValueError(f"unknown condition: {condition}")
