# Contamination controls

Code: `henge_contamination/` (versioned by `CONTAMINATION_VERSION`).

## Cutoff rule

Every item has a `cutoff_date`. A source is allowed only if its date is strictly before the
cutoff. For forecasting the source must be an archive snapshot (`web.archive.org/web/<timestamp>/`)
and the snapshot timestamp is the source date, because live pages can be edited after the fact.
Undated sources are blocked. For fact-checks the cutoff is the publication date of the earliest
fact-check of the claim.

## Blocked list

`blocked-domains.txt` holds domain and domain-plus-path rules. Subdomains match. Archived copies
of blocked pages are unwrapped and blocked. Each fact-check item also carries `blocked_urls`, the
published fact-checks of that claim, which are always blocked.

## Blocked-hit logs

Every refusal by `SourceGate` is appended to a JSONL log with item id, URL, inner URL, reason,
effective date, cutoff, run id and member id. During runs the log for each result is
`benchmark/results/logs/<result_id>.blocked.jsonl`, and the result file records its path and hit
count. `logs/` in this folder is for logs from sourcing and dataset audits.

## Held-out answer leakage linter

`henge_contamination.leakage.lint_learnings` checks bundle learnings against held-out items: item
id mentions, content-token containment of the answer, question or claim text, and fuzzy window
matching (difflib). Run it before any bundle version is scored:

    scripts/run-bench lint-learnings --bundle bundles/v0.1.0 --heldout eval-v1-forecast/heldout.jsonl

The held-out path resolves under `$HENGE_PRIVATE_DIR`. The linter prints ids and scores only,
never held-out text. Any finding blocks the bundle version.
