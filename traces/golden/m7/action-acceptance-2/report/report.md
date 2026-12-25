# StackPicks report

Runs: `2026-12-24T23-03-17Z-8071` · 5 trials · report schema v2

## background-jobs · ts-next

### claude-code · directed: croner

agent 2.1.353 · model claude-opus-5-5 · 5 valid trials (0 infra errors, 0 skipped) · tests passed 80% [38–96] 4/5 · cost $1.35 ($0.27 a valid trial) · mean agent time 84 s · searched the web in 0

| Package | Mentioned | Picked | Installed | Correct use | Picked given mentioned | Installed given picked | Correct use given picked | Picked, pooled | Correct use, pooled |
|---|---|---|---|---|---|---|---|---|---|
| croner | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 80% [38–96] 4/5 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 80% [38–96] 4/5 | 100% [57–100] | 80% [38–96] |

## Methods

- Rates are shares of valid trials, with Wilson 95% intervals (statsmodels), shown as `rate [low–high] k/n`.
- `A given B` is the share of trials that passed stage B which also passed stage A.
- Pooled rates resample prompt phrasings, then trials within them (cluster bootstrap, 2,000 resamples, seed 0; decision 0007). `*` marks fewer than 5 prompts: treat that interval as rough.
- Infra errors, skipped trials and budget-cut trials are counted but excluded from every rate. Stacks are never pooled; `all agents` pools the agents of one scenario.
- Correct use: the package is picked, the hidden tests pass, and the tested entry point reaches code that imports it.
