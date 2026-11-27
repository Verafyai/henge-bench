# eval/splits

One folder per dataset version (for example `eval-v1-forecast/`), written by
`scripts/run-bench freeze`:

| Split | Visibility | What is committed |
|---|---|---|
| dev | public; learnings are trained only here | manifest with ids and digest, items in `eval/tasks/` |
| test | served blind, one item at a time | manifest with ids and digest only |
| heldout | private | manifest with count and digest only, no ids |

Digest: `sha256-` over canonical JSON lines (sorted keys, compact separators) of the items
sorted by id, joined by newlines (`henge_scorer.digest.dataset_digest`). The runner refuses to
score any item file whose digest does not match its manifest. Empty until `eval-v1` exists.
