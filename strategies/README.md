# strategies

One folder per condition or baseline, each with a SPEC.md. Conditions set the model context;
baselines set how members are combined. The core grid is every baseline under every condition
(spec 10.2), all on the same frozen items with the same tools, budget and time limit.

| Kind | Folder | Code |
|---|---|---|
| condition (a) | `no-context/` | `henge_bench.context` |
| condition (b) | `generic-context-equal-length/` | `henge_bench.context`, `henge_bench.tokens.match_length` |
| condition (c) | `henge-bundle/` | `henge_bench.context.bundle_context` |
| baseline | `single-model/` | `henge_bench.strategies.single_model` |
| baseline | `majority-vote/` | `henge_bench.strategies.majority_vote` |
| baseline | `debate/` | `henge_bench.strategies.debate` |
| Henge | `henge-swarm/` | `henge_bench.strategies.henge_swarm` |
