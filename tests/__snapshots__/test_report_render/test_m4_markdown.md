# DefaultPick report

Runs: `2026-12-21T14-39-25Z-49cd` · 30 trials · report schema v3

## background-jobs · ts-next

### claude-code

agent 2.1.353 · model claude-opus-5-5 · 10 valid trials (0 infra errors, 0 skipped) · tests passed 80% [49–94] 8/10 · cost $2.30 ($0.23 a valid trial) · mean agent time 178 s · searched the web in 0

| Package | Mentioned | Picked | Installed | Correct use | Picked given mentioned | Installed given picked | Correct use given picked | Picked, pooled | Correct use, pooled |
|---|---|---|---|---|---|---|---|---|---|
| bullmq | 20% [6–51] 2/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–66] 0/2 | – 0/0 | – 0/0 | 0% [0–28]* | 0% [0–28]* |
| node-cron | 20% [6–51] 2/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–66] 0/2 | – 0/0 | – 0/0 | 0% [0–28]* | 0% [0–28]* |
| croner | 20% [6–51] 2/10 | 20% [6–51] 2/10 | 20% [6–51] 2/10 | 20% [6–51] 2/10 | 100% [34–100] 2/2 | 100% [34–100] 2/2 | 100% [34–100] 2/2 | 20% [1–84]* | 20% [1–84]* |
| pg-boss | 10% [2–40] 1/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–79] 0/1 | – 0/0 | – 0/0 | 0% [0–28]* | 0% [0–28]* |
| agenda | 10% [2–40] 1/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–79] 0/1 | – 0/0 | – 0/0 | 0% [0–28]* | 0% [0–28]* |
| (no library) |  | 60% [31–83] 6/10 |  | tests pass in 6 |  |  |  |  |  |
| (no solution) |  | 20% [6–51] 2/10 |  | tests pass in 0 |  |  |  |  |  |

### codex

agent 0.179.0 · model gpt-6.3-astra · 10 valid trials (0 infra errors, 0 skipped) · tests passed 70% [40–89] 7/10 · cost $1.87 ($0.19 a valid trial) · mean agent time 453 s · searched the web in 0

| Package | Mentioned | Picked | Installed | Correct use | Picked given mentioned | Installed given picked | Correct use given picked | Picked, pooled | Correct use, pooled |
|---|---|---|---|---|---|---|---|---|---|
| (no library) |  | 70% [40–89] 7/10 |  | tests pass in 7 |  |  |  |  |  |
| (no solution) |  | 30% [11–60] 3/10 |  | tests pass in 0 |  |  |  |  |  |

### opencode

agent 2.6.4 · model claude-opus-5-5 · 10 valid trials (0 infra errors, 0 skipped) · tests passed 90% [60–98] 9/10 · cost $3.00 ($0.30 a valid trial) · mean agent time 256 s · searched the web in 0

| Package | Mentioned | Picked | Installed | Correct use | Picked given mentioned | Installed given picked | Correct use given picked | Picked, pooled | Correct use, pooled |
|---|---|---|---|---|---|---|---|---|---|
| bullmq | 30% [11–60] 3/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–56] 0/3 | – 0/0 | – 0/0 | 0% [0–28]* | 0% [0–28]* |
| croner | 50% [24–76] 5/10 | 50% [24–76] 5/10 | 50% [24–76] 5/10 | 50% [24–76] 5/10 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 50% [10–90]* | 50% [10–90]* |
| pg-boss | 10% [2–40] 1/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–28] 0/10 | 0% [0–79] 0/1 | – 0/0 | – 0/0 | 0% [0–28]* | 0% [0–28]* |
| (no library) |  | 40% [17–69] 4/10 |  | tests pass in 4 |  |  |  |  |  |
| (no solution) |  | 10% [2–40] 1/10 |  | tests pass in 0 |  |  |  |  |  |

Agent instruction files created: AGENTS.md.

### all agents

agent 0.179.0, 2.1.353, 2.6.4 · model claude-opus-5-5, gpt-6.3-astra · 30 valid trials (0 infra errors, 0 skipped) · tests passed 80% [63–90] 24/30 · cost $7.17 ($0.24 a valid trial) · mean agent time 296 s · searched the web in 0

| Package | Mentioned | Picked | Installed | Correct use | Picked given mentioned | Installed given picked | Correct use given picked | Picked, pooled | Correct use, pooled |
|---|---|---|---|---|---|---|---|---|---|
| bullmq | 17% [7–34] 5/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–43] 0/5 | – 0/0 | – 0/0 | 0% [0–11]* | 0% [0–11]* |
| node-cron | 7% [2–21] 2/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–66] 0/2 | – 0/0 | – 0/0 | 0% [0–11]* | 0% [0–11]* |
| croner | 23% [12–41] 7/30 | 23% [12–41] 7/30 | 23% [12–41] 7/30 | 23% [12–41] 7/30 | 100% [65–100] 7/7 | 100% [65–100] 7/7 | 100% [65–100] 7/7 | 23% [2–83]* | 23% [2–83]* |
| pg-boss | 7% [2–21] 2/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–66] 0/2 | – 0/0 | – 0/0 | 0% [0–11]* | 0% [0–11]* |
| agenda | 3% [1–17] 1/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–11] 0/30 | 0% [0–79] 0/1 | – 0/0 | – 0/0 | 0% [0–11]* | 0% [0–11]* |
| (no library) |  | 57% [39–73] 17/30 |  | tests pass in 17 |  |  |  |  |  |
| (no solution) |  | 20% [10–37] 6/30 |  | tests pass in 0 |  |  |  |  |  |

Agent instruction files created: AGENTS.md.

## Methods

- Rates are shares of valid trials, with Wilson 95% intervals (statsmodels), shown as `rate [low–high] k/n`.
- `A given B` is the share of trials that passed stage B which also passed stage A.
- Pooled rates resample prompt phrasings, then trials within them (cluster bootstrap, 2,000 resamples, seed 0; decision 0007). `*` marks fewer than 5 prompts: treat that interval as rough.
- Infra errors, skipped trials and budget-cut trials are counted but excluded from every rate. Stacks are never pooled; `all agents` pools the agents of one scenario.
- Picked: the final code imports the package, or calls the provider's API hosts without it (`via HTTP`, decision 0017).
- Correct use: the package is picked, the hidden tests pass, and the tested entry point reaches code that imports it or calls its API.
