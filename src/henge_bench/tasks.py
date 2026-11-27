"""Task items: loading, schema validation, prompts, answer parsing, splits and digests."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

import jsonschema

from henge_bench.paths import SCHEMAS_DIR
from henge_scorer.digest import canonical_json, dataset_digest

SYNTHETIC_LABEL = "synthetic test fixture, not a benchmark"
ITEM_SCHEMAS = {"forecast": "forecast-item.schema.json", "factcheck": "factcheck-item.schema.json"}
ANSWER_SCHEMAS = {
    "forecast": "forecast-answer.schema.json",
    "factcheck": "factcheck-answer.schema.json",
}


def _schema(name: str) -> dict:
    return json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))


def validate_item(item: Mapping) -> None:
    kind = item.get("type")
    if kind not in ITEM_SCHEMAS:
        raise ValueError(f"unknown item type: {kind!r}")
    jsonschema.validate(item, _schema(ITEM_SCHEMAS[kind]))


def load_items(path: Path) -> list[dict]:
    items = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}:{n}: invalid JSON: {e}") from e
        validate_item(item)
        items.append(item)
    ids = [i["id"] for i in items]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: duplicate item ids")
    return items


def is_synthetic(items: Iterable[Mapping]) -> bool:
    return any(i.get("synthetic") for i in items)


def label_of(item: Mapping) -> bool:
    ans = item["answer"]
    return bool(ans["outcome"]) if item["type"] == "forecast" else ans["verdict"] == "true"


def public_view(item: Mapping) -> dict:
    """What a model may see: never the answer, never blocked URLs."""
    keep = {"id", "type", "question", "resolution_criteria", "cutoff_date", "claim", "claim_date"}
    return {k: v for k, v in item.items() if k in keep}


FORECAST_INSTRUCTIONS = (
    "Answer the forecasting question as of the cutoff date. Use only information available "
    'before that date. Reply with one JSON object: {"p_yes": <probability 0 to 1>, '
    '"rationale": "<short reason>"}'
)
FACTCHECK_INSTRUCTIONS = (
    "Judge whether the claim is true or false. Do not consult published fact-checks of this "
    'claim. Reply with one JSON object: {"verdict": "true" or "false", "confidence": '
    '<0.5 to 1>, "rationale": "<short reason>"}'
)


def item_prompt(item: Mapping) -> str:
    v = public_view(item)
    if item["type"] == "forecast":
        body = (
            f"Question: {v['question']}\nResolution criteria: {v['resolution_criteria']}\n"
            f"Cutoff date: {v['cutoff_date']}"
        )
        return f"{FORECAST_INSTRUCTIONS}\n\n{body}"
    body = f"Claim: {v['claim']}\nClaim date: {v.get('claim_date', 'unknown')}"
    return f"{FACTCHECK_INSTRUCTIONS}\n\n{body}"


@dataclass(frozen=True)
class ParsedAnswer:
    p: float | None
    rationale: str
    ok: bool
    raw: str


def _first_json_object(text: str) -> dict | None:
    dec = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = dec.raw_decode(text[i:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return obj
    return None


def parse_answer(kind: str, text: str) -> ParsedAnswer:
    obj = _first_json_object(text or "")
    if obj is None:
        return ParsedAnswer(None, "", False, text)
    try:
        jsonschema.validate(obj, _schema(ANSWER_SCHEMAS[kind]))
    except jsonschema.ValidationError:
        return ParsedAnswer(None, "", False, text)
    rationale = str(obj.get("rationale", ""))
    if kind == "forecast":
        return ParsedAnswer(float(obj["p_yes"]), rationale, True, text)
    conf = float(obj["confidence"])
    p = conf if obj["verdict"] == "true" else 1.0 - conf
    return ParsedAnswer(p, rationale, True, text)


def render_answer(kind: str, p: float, rationale: str) -> str:
    if kind == "forecast":
        return json.dumps({"p_yes": round(p, 6), "rationale": rationale})
    verdict = "true" if p >= 0.5 else "false"
    return json.dumps(
        {"verdict": verdict, "confidence": round(max(p, 1 - p), 6), "rationale": rationale}
    )


def assign_split(item_id: str, salt: str, ratios: Mapping[str, float]) -> str:
    """Deterministic split assignment by sha256(salt:id). Ratios must sum to 1."""
    if abs(sum(ratios.values()) - 1.0) > 1e-9:
        raise ValueError("split ratios must sum to 1")
    h = int(hashlib.sha256(f"{salt}:{item_id}".encode()).hexdigest()[:16], 16) / 16**16
    acc = 0.0
    names = sorted(ratios)
    for name in names:
        acc += ratios[name]
        if h < acc:
            return name
    return names[-1]


def make_splits(items: list[dict], salt: str, ratios: Mapping[str, float]) -> dict:
    """Return {split: {"items": [...], "manifest": {...}}}. Heldout manifests carry no ids."""
    groups: dict[str, list[dict]] = {k: [] for k in ratios}
    for it in items:
        groups[assign_split(it["id"], salt, ratios)].append(it)
    out = {}
    for name, rows in groups.items():
        rows.sort(key=lambda r: r["id"])
        manifest = {
            "split": name,
            "count": len(rows),
            "digest": dataset_digest(rows) if rows else None,
            "salt_sha256": hashlib.sha256(salt.encode()).hexdigest(),
        }
        if name == "test":
            manifest["ids"] = [r["id"] for r in rows]
        if name == "dev":
            manifest["ids"] = [r["id"] for r in rows]
        out[name] = {"items": rows, "manifest": manifest}
    return out


def write_jsonl(path: Path, rows: Iterable[Mapping]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(canonical_json(r) + "\n" for r in rows), encoding="utf-8")
