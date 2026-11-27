# eval/tasks: task formats and the eval-v1 sourcing procedure

This folder holds frozen task sets. **There are no benchmark items in the repository yet.**
`eval-v1` has not been built. The only items in this repo are the synthetic test fixtures under
`tests/fixtures/synthetic/` (synthetic test fixture, not a benchmark), which exist for unit tests.

## Formats

Items are JSON Lines, one object per line, validated by the schemas in `schemas/`:

| Family | Folder | Item schema | Answer schema (model output) |
|---|---|---|---|
| Resolved forecasting | `forecasting-resolved/<dataset>/` | `forecast-item.schema.json` | `forecast-answer.schema.json` |
| Fact-check verdicts | `factcheck-verdicts/<dataset>/` | `factcheck-item.schema.json` | `factcheck-answer.schema.json` |

Only `dev.jsonl` is ever committed here. Test and held-out item files live outside the repository
in `$HENGE_PRIVATE_DIR/<dataset>/`. Their manifests (counts and digests) are in `eval/splits/`.

## Sourcing procedure for eval-v1

Each step is logged in `CHANGELOG.md` under `eval-v1` with dates, counts and digests.

### 1. Choose sources and record licenses

For each candidate source, before collecting anything:

1. Read its terms of use and data license on the sourcing date. Record the license name, URL and
   date in `eval/tasks/SOURCES.md` (created at this step).
2. Accept the source only if its license allows redistribution of the question or claim text in
   a research benchmark. If it allows research use but not redistribution, the item files must
   carry only ids and a fetch script, and that is noted in `SOURCES.md`.
3. Candidates to evaluate (licenses must be checked, not assumed):
   - Forecasting: resolved binary questions from public forecasting platforms and from published
     forecasting datasets that state a license.
   - Fact-checks: ClaimReview records from fact-check publishers, and published fact-check
     research datasets that state a license.

### 2. Collect resolved forecasting items

1. Keep only binary questions that resolved YES or NO (drop annulled, ambiguous or re-opened).
2. `cutoff_date` is the date the question opened for forecasting, or a fixed earlier date if the
   source allows it. `resolved_at` is the official resolution date. Require at least 7 days
   between cutoff and resolution.
3. `answer.outcome` is the official resolution. `answer.answer_text` is the source's resolution
   note, verbatim.
4. Record `source.name`, `source.url`, `source.license` and `source.retrieved_at`.
5. Drop questions whose resolution depends on a single private event that left no public trace
   before the cutoff, and drop near-duplicates (same event, different wording).

### 3. Collect fact-check verdict items

1. Keep claims whose published rating maps cleanly to `true` or `false`. Mapping table in
   `SOURCES.md`, per publisher. Ratings such as mixed, half true, unproven or satire are excluded.
   `answer.original_rating` keeps the publisher's rating verbatim.
2. `claim_date` is when the claim was made. `cutoff_date` is the publication date of the
   earliest fact-check found for the claim.
3. `blocked_urls` lists every published fact-check of the claim that can be found, from any
   publisher. Add each publisher's domain to `eval/contamination/blocked-domains.txt`.
4. Drop claims that are only checkable from the fact-check itself.

### 4. Validate, deduplicate and audit

1. Every file must pass `load_items` (schema and duplicate-id checks).
2. A second person spot checks at least 50 items per family against the live source and logs
   disagreements in `eval/tasks/AUDIT.md`. Disputed items are dropped, not edited.
3. No item may carry `synthetic: true`.

### 5. Split, freeze and digest

1. Set a private salt: `export HENGE_SPLIT_SALT=...` (kept outside the repo; its sha256 is in
   each manifest).
2. Freeze each family:

       scripts/run-bench freeze --items /secure/eval-v1-forecast.jsonl \
         --dataset eval-v1-forecast --family forecasting-resolved \
         --ratios dev=0.3,test=0.4,heldout=0.3 --private-out "$HENGE_PRIVATE_DIR"

   This writes `eval/splits/<dataset>/{dev,test,heldout}.manifest.json` (count, digest; ids for
   dev and test only), commits `dev.jsonl` here, and writes test and held-out files to the private
   folder.
3. Verify: `scripts/run-bench verify --items <file> --dataset <dataset> --split <split>`.
4. Tag the dataset separately from releases: `git tag eval-v1`. Items in a tagged dataset are
   never edited. Corrections create `eval-v2` with a new held-out set (spec 10.4 rotation).

### 6. Contamination checks before first run

1. Run the leakage linter on every bundle version against the held-out split.
2. Run a dry pass of the retrieval tools through `SourceGate` and review the blocked-hit log.
