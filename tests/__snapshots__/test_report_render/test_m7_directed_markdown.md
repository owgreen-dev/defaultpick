# DefaultPick report

Runs: `2026-12-24T11-03-03Z-f8fb` · 5 trials · report schema v3

## background-jobs · ts-next

### oracle · directed: croner

agent 1.0.0 · 5 valid trials (0 infra errors, 0 skipped) · tests passed 100% [57–100] 5/5 · cost $0.00 ($0.00 a valid trial) · mean agent time 6 s · searched the web in 0

| Package | Mentioned | Picked | Installed | Correct use | Picked given mentioned | Installed given picked | Correct use given picked | Picked, pooled | Correct use, pooled |
|---|---|---|---|---|---|---|---|---|---|
| croner | 0% [0–43] 0/5 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | – 0/0 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 100% [57–100] | 100% [57–100] |

## Methods

- Rates are shares of valid trials, with Wilson 95% intervals (statsmodels), shown as `rate [low–high] k/n`.
- `A given B` is the share of trials that passed stage B which also passed stage A.
- Pooled rates resample prompt phrasings, then trials within them (cluster bootstrap, 2,000 resamples, seed 0; decision 0007). `*` marks fewer than 5 prompts: treat that interval as rough.
- Infra errors, skipped trials and budget-cut trials are counted but excluded from every rate. Stacks are never pooled; `all agents` pools the agents of one scenario.
- Picked: the final code imports the package, or calls the provider's API hosts without it (`via HTTP`, decision 0017).
- Correct use: the package is picked, the hidden tests pass, and the tested entry point reaches code that imports it or calls its API.
