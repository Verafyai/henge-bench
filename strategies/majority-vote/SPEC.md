# Baseline: majority vote of N

Each pool member answers independently (N = size of `members.pool`). The predicted label is the
majority side (p > 0.5 versus p < 0.5); a tie defers to the mean probability. The probability for
Brier and ECE is the mean of the members' probabilities. Unparseable answers are dropped from the
vote; if none parse, the item counts as missing.
