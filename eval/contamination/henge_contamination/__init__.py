"""Contamination controls: cutoff-date source filter, blocked-domain list with hit logging,
and the held-out answer leakage linter (spec 10.1 and 10.4)."""

CONTAMINATION_VERSION = "1.0.0"

from henge_contamination.leakage import LeakageFinding, lint_learnings  # noqa: E402
from henge_contamination.sources import (  # noqa: E402
    BlockedHitLog,
    BlockList,
    SourceGate,
    unwrap_archive_url,
)

__all__ = [
    "CONTAMINATION_VERSION",
    "BlockList",
    "BlockedHitLog",
    "LeakageFinding",
    "SourceGate",
    "lint_learnings",
    "unwrap_archive_url",
]
