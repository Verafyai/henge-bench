"""Source gate used by every retrieval tool during a benchmark run.

A source is allowed only if all of these hold:
1. Its host (and path prefix, if the rule has one) is not on the blocked list, and its URL is
   not one of the item's own blocked URLs (for fact-checks: the published fact-check itself).
   Archive URLs are unwrapped first, so an archived copy of a blocked page is still blocked.
2. Its date is strictly before the item's cutoff date. The date is the archive snapshot date
   when the URL is an archive snapshot, else the published date supplied by the tool.
3. If require_archive is set (default for forecasting), the URL must be an archive snapshot.
   Undated sources are blocked.

Every refusal is a blocked hit and is appended to the BlockedHitLog. No hit is dropped silently.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

_ARCHIVE_RE = re.compile(
    r"^https?://web\.archive\.org/web/(?P<ts>\d{8,14})(?:[a-z]{2}_)?/(?P<inner>.+)$",
    re.IGNORECASE,
)


def unwrap_archive_url(url: str) -> tuple[str, date | None]:
    """Return (inner_url, snapshot_date) for a Wayback Machine URL, else (url, None)."""
    m = _ARCHIVE_RE.match(url.strip())
    if not m:
        return url.strip(), None
    ts = m.group("ts")
    inner = m.group("inner")
    if not re.match(r"^https?://", inner, re.IGNORECASE):
        inner = "http://" + inner
    return inner, date(int(ts[0:4]), int(ts[4:6]), int(ts[6:8]))


def _host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


def _norm_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/") or "/"
    return f"{_host(url)}{path}".lower()


@dataclass(frozen=True)
class BlockRule:
    domain: str
    path_prefix: str = ""

    def matches(self, url: str) -> bool:
        host = _host(url)
        if not (host == self.domain or host.endswith("." + self.domain)):
            return False
        if not self.path_prefix:
            return True
        path = urlsplit(url).path.lower()
        return path == self.path_prefix or path.startswith(self.path_prefix.rstrip("/") + "/")

    def __str__(self) -> str:
        return self.domain + self.path_prefix


class BlockList:
    """Rules are 'domain' or 'domain/path/prefix', one per line; '#' starts a comment."""

    def __init__(self, rules: Iterable[BlockRule]):
        self.rules = list(rules)

    @classmethod
    def parse(cls, text: str) -> BlockList:
        rules = []
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip().lower()
            if not line:
                continue
            line = re.sub(r"^https?://", "", line)
            domain, _, path = line.partition("/")
            domain = domain[4:] if domain.startswith("www.") else domain
            rules.append(BlockRule(domain, ("/" + path.rstrip("/")) if path else ""))
        return cls(rules)

    @classmethod
    def load(cls, path: Path) -> BlockList:
        return cls.parse(Path(path).read_text(encoding="utf-8"))

    def match(self, url: str) -> BlockRule | None:
        for r in self.rules:
            if r.matches(url):
                return r
        return None


class BlockedHitLog:
    """Append-only JSONL log of every blocked hit. In memory if path is None."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else None
        self.entries: list[dict] = []
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.touch()

    def record(self, entry: dict) -> None:
        self.entries.append(entry)
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, sort_keys=True) + "\n")


@dataclass
class Decision:
    allowed: bool
    reason: str | None
    effective_date: date | None


class SourceGate:
    def __init__(self, blocklist: BlockList, log: BlockedHitLog, *, require_archive: bool):
        self.blocklist = blocklist
        self.log = log
        self.require_archive = require_archive

    def check(
        self,
        *,
        item_id: str,
        url: str,
        cutoff: date,
        published_at: date | None = None,
        item_blocked_urls: Iterable[str] = (),
        run_id: str | None = None,
        member_id: str | None = None,
    ) -> Decision:
        inner, snap = unwrap_archive_url(url)
        eff = snap or published_at
        reason = None
        rule = self.blocklist.match(inner)
        blocked_urls = {_norm_url(unwrap_archive_url(u)[0]) for u in item_blocked_urls}
        if _norm_url(inner) in blocked_urls:
            reason = "blocked_item_url"
        elif rule is not None:
            reason = f"blocked_domain:{rule}"
        elif self.require_archive and snap is None:
            reason = "not_archive_snapshot"
        elif eff is None:
            reason = "undated"
        elif eff >= cutoff:
            reason = "after_cutoff"
        if reason:
            self.log.record(
                {
                    "item_id": item_id,
                    "url": url,
                    "inner_url": inner,
                    "reason": reason,
                    "effective_date": eff.isoformat() if eff else None,
                    "cutoff": cutoff.isoformat(),
                    "run_id": run_id,
                    "member_id": member_id,
                }
            )
        return Decision(reason is None, reason, eff)
