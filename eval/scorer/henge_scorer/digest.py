"""Content digests for datasets, bundles and the scorer itself.

File-tree digest (same construction as .henge spec 6.6): sha256 over the sorted lines
"path\\0sha256(file)\\n". Dataset digest: sha256 over canonical JSON lines of items sorted by id.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from pathlib import Path


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def dataset_digest(items: Iterable[Mapping]) -> str:
    rows = sorted(items, key=lambda d: d["id"])
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item ids")
    h = hashlib.sha256("\n".join(canonical_json(r) for r in rows).encode("utf-8"))
    return "sha256-" + h.hexdigest()


def tree_digest(root: Path, *, suffixes: tuple[str, ...] | None = None) -> str:
    root = Path(root)
    lines = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        if suffixes and p.suffix not in suffixes:
            continue
        rel = p.relative_to(root).as_posix()
        lines.append(f"{rel}\0{hashlib.sha256(p.read_bytes()).hexdigest()}\n")
    return "sha256-" + hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def scorer_digest() -> str:
    return tree_digest(Path(__file__).parent, suffixes=(".py",))
