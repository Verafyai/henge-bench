# bundles

`.henge` bundles by version (`v0.1.0/`, `v0.2.0/`, ...) for the learning curve (spec 10.4). Each
folder holds `henge.yaml`, `strategies/` and `learnings/` exactly as published.

Empty on purpose. `v0.1.0` is added after the `eval-v1` dev split exists, with learnings
trained only on dev. Every version must pass the leakage linter against the held-out split before
it is scored. The learning-curve chart is held-out score against bundle version, with the
dev-minus-held-out gap reported next to it.
