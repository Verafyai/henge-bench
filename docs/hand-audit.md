# Hand audit of scorer decisions

Spec 10.3 asks for a hand audit of about 20 scorer decisions per task, published with the results.

1. After a run, draw a deterministic sample from a result file:

       scripts/run-bench audit-sample --result benchmark/results/<result_id>.json --n 20 > audit.csv

2. For each row, a person who did not build the scorer checks the item's answer key and the
   recorded prediction, and fills `auditor_agrees` (yes or no) and `auditor_note`.
3. Commit the filled CSV as `benchmark/audits/<result_id>.csv`. Any disagreement is investigated
   before the result is published; scorer bugs bump `SCORER_VERSION` and all affected results are
   re-scored.
