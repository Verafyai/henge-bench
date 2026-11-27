# Condition (b): generic context of equal token length

Rules out "more words helped". The context is drawn from `corpus.txt` (repeated if needed) and
truncated at a token boundary so that it has exactly as many bench tokens as the condition (c)
context for the same bundle version and Glyph set. Bench tokens are word runs and single
punctuation marks (`henge_bench.tokens`). Provider-reported input tokens are recorded per call so
the match can also be checked in each provider's own tokenizer after a run.

Test: `tests/test_tasks_tokens.py::test_length_matcher_exact_for_many_targets` and
`tests/test_context_strategies.py::test_conditions_equal_length`.
