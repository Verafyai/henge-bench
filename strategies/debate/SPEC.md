# Baseline: debate

2 to 3 models (`debate.models`, taken from the front of the pool) and a fixed number of rounds
(`debate.rounds`). Round 0: independent answers. Each later round: every model sees the other
models' latest answers and rationales and gives a revised answer. The final probability is the mean
of the last round's probabilities. No judge model.
