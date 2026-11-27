# Condition (c): the .henge bundle

The context is built from a bundle in `bundles/<version>/`:

1. A header line with the bundle id and version.
2. If the Strategy Glyph is on: the text of every strategy with `status: active`.
3. If the Learnings Glyph is on: every learning statement. Learnings must have
   `source_split: dev`; any other value aborts the run (spec 10.4).
4. The whole context is truncated to `learnings.max_context_tokens` bench tokens.

Before a bundle version is scored, the leakage linter must report zero findings against the
held-out split.
