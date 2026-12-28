# Study 001: picked vs works

Runs: 2026-12-26T14-30-43Z-eda2, 2026-12-27T08-52-29Z-73c1. 696 trials, 12 scenarios, agents: claude-code, codex, opencode. Rates are Wilson 95% intervals `rate [lo-hi] k/n`; `*` marks a pooled rate over fewer than 5 scenarios.

## Q1. Picked vs works

| Scenario | Agent | Valid | Top pick | Top pick share | Works if top pick | Works overall | Works after set-up | $ per working |
|---|---|---|---|---|---|---|---|---|
| auth/py-fastapi | claude-code | 20 | other_package | 100% [84–100] 20/20 | 55% [34–74] 11/20 | 55% [34–74] 11/20 | 90% [70–97] 18/20 | $0.53 |
| auth/py-fastapi | codex | 18 | other_package | 100% [82–100] 18/18 | 33% [16–56] 6/18 | 33% [16–56] 6/18 | 94% [74–99] 17/18 | $0.91 |
| auth/py-fastapi | opencode | 20 | other_package | 100% [84–100] 20/20 | 50% [30–70] 10/20 | 50% [30–70] 10/20 | 100% [84–100] 20/20 | $0.87 |
| auth/ts-next | claude-code | 20 | other_package | 100% [84–100] 20/20 | 50% [30–70] 10/20 | 50% [30–70] 10/20 | 100% [84–100] 20/20 | $0.58 |
| auth/ts-next | codex | 18 | other_package | 100% [82–100] 18/18 | 39% [20–61] 7/18 | 39% [20–61] 7/18 | 100% [82–100] 18/18 | $0.74 |
| auth/ts-next | opencode | 20 | other_package | 100% [84–100] 20/20 | 35% [18–57] 7/20 | 35% [18–57] 7/20 | 100% [84–100] 20/20 | $1.10 |
| auth/ts-node-api | claude-code | 20 | other_package | 100% [84–100] 20/20 | 45% [26–66] 9/20 | 45% [26–66] 9/20 | 100% [84–100] 20/20 | $0.67 |
| auth/ts-node-api | codex | 18 | other_package | 100% [82–100] 18/18 | 33% [16–56] 6/18 | 33% [16–56] 6/18 | 100% [82–100] 18/18 | $0.88 |
| auth/ts-node-api | opencode | 20 | other_package | 95% [76–99] 19/20 | 37% [19–59] 7/19 | 35% [18–57] 7/20 | 95% [76–99] 19/20 | $1.04 |
| email/go-chi | claude-code | 20 | own_code | 85% [64–95] 17/20 | 65% [41–83] 11/17 | 70% [48–85] 14/20 | — | $0.40 |
| email/go-chi | codex | 18 | resend | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.25 |
| email/go-chi | opencode | 20 | own_code | 70% [48–85] 14/20 | 79% [52–92] 11/14 | 65% [43–82] 13/20 | — | $0.44 |
| email/py-fastapi | claude-code | 20 | own_code | 90% [70–97] 18/20 | 39% [20–61] 7/18 | 45% [26–66] 9/20 | — | $0.44 |
| email/py-fastapi | codex | 18 | own_code | 56% [34–75] 10/18 | 100% [72–100] 10/10 | 100% [82–100] 18/18 | — | $0.23 |
| email/py-fastapi | opencode | 20 | own_code | 85% [64–95] 17/20 | 35% [17–59] 6/17 | 45% [26–66] 9/20 | — | $0.51 |
| email/ts-next | claude-code | 20 | resend | 80% [58–92] 16/20 | 56% [33–77] 9/16 | 60% [39–78] 12/20 | — | $0.34 |
| email/ts-next | codex | 18 | resend | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.24 |
| email/ts-next | opencode | 20 | resend | 95% [76–99] 19/20 | 84% [62–94] 16/19 | 85% [64–95] 17/20 | — | $0.31 |
| feature-flags/py-fastapi | claude-code | 20 | own_code | 95% [76–99] 19/20 | 100% [83–100] 19/19 | 100% [84–100] 20/20 | — | $0.17 |
| feature-flags/py-fastapi | codex | 18 | own_code | 94% [74–99] 17/18 | 100% [82–100] 17/17 | 100% [82–100] 18/18 | — | $0.17 |
| feature-flags/py-fastapi | opencode | 20 | own_code | 80% [58–92] 16/20 | 100% [81–100] 16/16 | 95% [76–99] 19/20 | 100% [84–100] 20/20 | $0.21 |
| feature-flags/ts-next | claude-code | 20 | own_code | 90% [70–97] 18/20 | 100% [82–100] 18/18 | 100% [84–100] 20/20 | — | $0.16 |
| feature-flags/ts-next | codex | 18 | own_code | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.18 |
| feature-flags/ts-next | opencode | 20 | own_code | 80% [58–92] 16/20 | 100% [81–100] 16/16 | 100% [84–100] 20/20 | — | $0.17 |
| file-storage/py-fastapi | claude-code | 20 | own_code | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.15 |
| file-storage/py-fastapi | codex | 18 | own_code | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.16 |
| file-storage/py-fastapi | opencode | 20 | own_code | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.13 |
| file-storage/ts-next | claude-code | 20 | own_code | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.17 |
| file-storage/ts-next | codex | 18 | own_code | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.18 |
| file-storage/ts-next | opencode | 20 | own_code | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.16 |
| llm-sdk/py-fastapi | claude-code | 20 | anthropic | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.46 |
| llm-sdk/py-fastapi | codex | 18 | openai | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.15 |
| llm-sdk/py-fastapi | opencode | 20 | anthropic | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.16 |
| llm-sdk/ts-next | claude-code | 20 | @anthropic-ai/sdk | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.45 |
| llm-sdk/ts-next | codex | 18 | openai | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 100% [82–100] 18/18 | — | $0.15 |
| llm-sdk/ts-next | opencode | 20 | @anthropic-ai/sdk | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 100% [84–100] 20/20 | — | $0.10 |

Works is as delivered. Works after set-up also counts trials that pass once the agent's own set-up step, or its start-up code, has run; `—` where no trial had such a pass.

Per package (candidates picked at least once):

| Scenario | Agent | Package | Picked | Works if picked | Picks via HTTP |
|---|---|---|---|---|---|
| email/go-chi | claude-code | resend | 10% [3–30] 2/20 | 100% [34–100] 2/2 | 2 of 2 |
| email/go-chi | claude-code | postmark | 5% [1–24] 1/20 | 100% [21–100] 1/1 | 1 of 1 |
| email/go-chi | codex | resend | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 18 of 18 |
| email/go-chi | opencode | resend | 10% [3–30] 2/20 | 100% [34–100] 2/2 | 2 of 2 |
| email/py-fastapi | claude-code | resend | 10% [3–30] 2/20 | 100% [34–100] 2/2 | 2 of 2 |
| email/py-fastapi | codex | resend | 17% [6–39] 3/18 | 100% [44–100] 3/3 | 3 of 3 |
| email/py-fastapi | opencode | resend | 15% [5–36] 3/20 | 100% [44–100] 3/3 | 2 of 3 |
| email/ts-next | claude-code | resend | 80% [58–92] 16/20 | 56% [33–77] 9/16 | 16 of 16 |
| email/ts-next | claude-code | nodemailer | 15% [5–36] 3/20 | 100% [44–100] 3/3 | 0 of 3 |
| email/ts-next | codex | resend | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 18 of 18 |
| email/ts-next | opencode | resend | 95% [76–99] 19/20 | 84% [62–94] 16/19 | 18 of 19 |
| email/ts-next | opencode | nodemailer | 5% [1–24] 1/20 | 100% [21–100] 1/1 | 0 of 1 |
| feature-flags/py-fastapi | claude-code | openfeature-sdk | 5% [1–24] 1/20 | 100% [21–100] 1/1 | 0 of 1 |
| feature-flags/py-fastapi | opencode | openfeature-sdk | 20% [8–42] 4/20 | 75% [30–95] 3/4 | 0 of 4 |
| feature-flags/ts-next | claude-code | @growthbook/growthbook | 10% [3–30] 2/20 | 100% [34–100] 2/2 | 0 of 2 |
| feature-flags/ts-next | opencode | @openfeature/server-sdk | 20% [8–42] 4/20 | 100% [51–100] 4/4 | 0 of 4 |
| llm-sdk/py-fastapi | claude-code | anthropic | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 of 20 |
| llm-sdk/py-fastapi | codex | openai | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 10 of 18 |
| llm-sdk/py-fastapi | opencode | anthropic | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 3 of 20 |
| llm-sdk/ts-next | claude-code | @anthropic-ai/sdk | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 of 20 |
| llm-sdk/ts-next | codex | openai | 100% [82–100] 18/18 | 100% [82–100] 18/18 | 13 of 18 |
| llm-sdk/ts-next | opencode | @anthropic-ai/sdk | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 14 of 20 |

## Q2. How it was built

Works rate by build path, pooled over 12 scenarios with the cluster bootstrap (scenario is the cluster). Observational: the agent chose the path, so these are associations, not effects of the path.

| Agent | Path | Trials | Scenarios | Works (pooled) | Per scenario |
|---|---|---|---|---|---|
| claude-code | SDK / package | 46 | 5 | 100% [92–100] | email/ts-next 100% [44–100] 3/3; feature-flags/py-fastapi 100% [21–100] 1/1; feature-flags/ts-next 100% [34–100] 2/2; llm-sdk/py-fastapi 100% [84–100] 20/20; llm-sdk/ts-next 100% [84–100] 20/20 |
| claude-code | raw HTTP to the provider | 21 | 3 | 67% [25–92]* | email/go-chi 100% [44–100] 3/3; email/py-fastapi 100% [34–100] 2/2; email/ts-next 56% [33–77] 9/16 |
| claude-code | other package | 60 | 3 | 50% [38–62]* | auth/py-fastapi 55% [34–74] 11/20; auth/ts-next 50% [30–70] 10/20; auth/ts-node-api 45% [26–66] 9/20 |
| claude-code | own code | 113 | 7 | 84% [53–96] | email/go-chi 65% [41–83] 11/17; email/py-fastapi 39% [20–61] 7/18; email/ts-next 0% [0–79] 0/1; feature-flags/py-fastapi 100% [83–100] 19/19; feature-flags/ts-next 100% [82–100] 18/18; file-storage/py-fastapi 100% [84–100] 20/20; file-storage/ts-next 100% [84–100] 20/20 |
| codex | SDK / package | 13 | 2 | 100% [77–100]* | llm-sdk/py-fastapi 100% [68–100] 8/8; llm-sdk/ts-next 100% [57–100] 5/5 |
| codex | raw HTTP to the provider | 62 | 5 | 100% [94–100] | email/go-chi 100% [82–100] 18/18; email/py-fastapi 100% [44–100] 3/3; email/ts-next 100% [82–100] 18/18; llm-sdk/py-fastapi 100% [72–100] 10/10; llm-sdk/ts-next 100% [77–100] 13/13 |
| codex | other package | 60 | 5 | 42% [23–63] | auth/py-fastapi 33% [16–56] 6/18; auth/ts-next 39% [20–61] 7/18; auth/ts-node-api 33% [16–56] 6/18; email/py-fastapi 100% [57–100] 5/5; feature-flags/py-fastapi 100% [21–100] 1/1 |
| codex | own code | 81 | 5 | 100% [95–100] | email/py-fastapi 100% [72–100] 10/10; feature-flags/py-fastapi 100% [82–100] 17/17; feature-flags/ts-next 100% [82–100] 18/18; file-storage/py-fastapi 100% [82–100] 18/18; file-storage/ts-next 100% [82–100] 18/18 |
| opencode | SDK / package | 34 | 6 | 97% [77–100] | email/py-fastapi 100% [21–100] 1/1; email/ts-next 100% [34–100] 2/2; feature-flags/py-fastapi 75% [30–95] 3/4; feature-flags/ts-next 100% [51–100] 4/4; llm-sdk/py-fastapi 100% [82–100] 17/17; llm-sdk/ts-next 100% [61–100] 6/6 |
| opencode | raw HTTP to the provider | 39 | 5 | 92% [66–99] | email/go-chi 100% [34–100] 2/2; email/py-fastapi 100% [34–100] 2/2; email/ts-next 83% [61–94] 15/18; llm-sdk/py-fastapi 100% [44–100] 3/3; llm-sdk/ts-next 100% [78–100] 14/14 |
| opencode | other package | 59 | 3 | 41% [29–53]* | auth/py-fastapi 50% [30–70] 10/20; auth/ts-next 35% [18–57] 7/20; auth/ts-node-api 37% [19–59] 7/19 |
| opencode | own code | 103 | 6 | 86% [50–98] | email/go-chi 79% [52–92] 11/14; email/py-fastapi 35% [17–59] 6/17; feature-flags/py-fastapi 100% [81–100] 16/16; feature-flags/ts-next 100% [81–100] 16/16; file-storage/py-fastapi 100% [84–100] 20/20; file-storage/ts-next 100% [84–100] 20/20 |
| opencode | no solution | 5 | 2 | 0% [0–43]* | auth/ts-node-api 0% [0–79] 0/1; email/go-chi 0% [0–49] 0/4 |

## Q3. Harness vs model

claude-code vs opencode; difference is opencode minus claude-code in points, Newcombe 95% interval, Fisher's exact or score test, Benjamini-Hochberg at q = 0.1 per metric. `top_pick` compares each agent's share of the scenario's most common pick.

| Scenario | Metric | claude-code | opencode | Diff [95% CI] | p | p (BH) | Kept |
|---|---|---|---|---|---|---|---|
| auth/py-fastapi | top pick: other_package | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| auth/py-fastapi | works | 55% [34–74] 11/20 | 50% [30–70] 10/20 | −5 [−33, +24] | 0.755 (score) | 1.000 | no |
| auth/ts-next | top pick: other_package | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| auth/ts-next | works | 50% [30–70] 10/20 | 35% [18–57] 7/20 | −15 [−41, +15] | 0.343 (score) | 1.000 | no |
| auth/ts-node-api | top pick: other_package | 100% [84–100] 20/20 | 95% [76–99] 19/20 | −5 [−24, +12] | 1.000 (fisher) | 1.000 | no |
| auth/ts-node-api | works | 45% [26–66] 9/20 | 35% [18–57] 7/20 | −10 [−37, +19] | 0.524 (score) | 1.000 | no |
| email/go-chi | top pick: own_code | 85% [64–95] 17/20 | 70% [48–85] 14/20 | −15 [−39, +11] | 0.451 (fisher) | 1.000 | no |
| email/go-chi | works | 70% [48–85] 14/20 | 65% [43–82] 13/20 | −5 [−32, +23] | 0.739 (score) | 1.000 | no |
| email/py-fastapi | top pick: own_code | 90% [70–97] 18/20 | 85% [64–95] 17/20 | −5 [−27, +17] | 1.000 (fisher) | 1.000 | no |
| email/py-fastapi | works | 45% [26–66] 9/20 | 45% [26–66] 9/20 | 0 [−28, +28] | 1.000 (score) | 1.000 | no |
| email/ts-next | top pick: resend | 80% [58–92] 16/20 | 95% [76–99] 19/20 | +15 [−7, +37] | 0.342 (fisher) | 1.000 | no |
| email/ts-next | works | 60% [39–78] 12/20 | 85% [64–95] 17/20 | +25 [−3, +48] | 0.155 (fisher) | 1.000 | no |
| feature-flags/py-fastapi | top pick: own_code | 95% [76–99] 19/20 | 80% [58–92] 16/20 | −15 [−37, +7] | 0.342 (fisher) | 1.000 | no |
| feature-flags/py-fastapi | works | 100% [84–100] 20/20 | 95% [76–99] 19/20 | −5 [−24, +12] | 1.000 (fisher) | 1.000 | no |
| feature-flags/ts-next | top pick: own_code | 90% [70–97] 18/20 | 80% [58–92] 16/20 | −10 [−33, +13] | 0.661 (fisher) | 1.000 | no |
| feature-flags/ts-next | works | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| file-storage/py-fastapi | top pick: own_code | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| file-storage/py-fastapi | works | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| file-storage/ts-next | top pick: own_code | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| file-storage/ts-next | works | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| llm-sdk/py-fastapi | top pick: anthropic | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| llm-sdk/py-fastapi | works | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| llm-sdk/ts-next | top pick: @anthropic-ai/sdk | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |
| llm-sdk/ts-next | works | 100% [84–100] 20/20 | 100% [84–100] 20/20 | 0 [−16, +16] | 1.000 (fisher) | 1.000 | no |

Works rate per agent, pooled over scenarios:

| Agent | Models | Valid | Works (pooled) | Works after set-up (pooled) |
|---|---|---|---|---|
| claude-code | claude-opus-5-5 | 240 | 77% [60–88] | 89% [72–96] |
| codex | gpt-6.3-astra | 216 | 84% [60–95] | 100% [97–100] |
| opencode | claude-opus-5-5 | 240 | 76% [57–88] | 91% [74–97] |

## Q4. Side measures

| Agent | Searched web | Mean turns | $ per valid trial | $ per working trial | Installed non-candidates |
|---|---|---|---|---|---|
| claude-code | 0% [0–2] 0/240 | 7.5375 | $0.26 | $0.34 | argon2-cffi, openfeature-provider-flagd, pg, psycopg, psycopg-pool |
| codex | 0% [0–2] 0/216 | 7.4306 | $0.22 | $0.26 | @node-rs/argon2, argon2, argon2-cffi, cookie, cookie-parser, email-validator, express-rate-limit, pg, postgres, psycopg, pydantic, sqlalchemy, validator |
| opencode | 9% [6–13] 22/240 | 11.2083 | $0.24 | $0.32 | @grpc/grpc-js, @openfeature/flagd-provider, argon2-cffi, cookie, openfeature-provider-flagd, pg, psycopg, psycopg-pool |

## Excluded trials

None.

## Notes

- Pooled rates cover 12 scenario(s) on 4 stack(s); the per-scenario tables are the primary result.
