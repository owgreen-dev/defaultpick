# 0008: one LiteLLM team per run, one key per trial; results v3, records v2, manifest v2

Date: 2026-12-21 (M4)

## Context

M1 gave each run one LiteLLM virtual key with `max_budget` and ran trials one at a time,
so a trial's cost was the key's spend before and after it. M4 runs trials concurrently,
which breaks that: several trials spend on the same key at once.

M4 also needs to tell three cases apart, and M1 couldn't:
- a trial that never started because money ran low;
- a trial the budget cut off partway;
- a trial that finished.

## Decision

1. **A team per run, a key per trial.** A live run creates one LiteLLM team whose
   `max_budget` is `--budget-usd`; this is the run's hard cap. Each trial gets its own key
   in that team with `max_budget = min(scenario max_usd, money left)`. A trial's cost is its
   key's spend, exact even with concurrent trials. The spec says "a virtual key per run with
   max_budget"; the team keeps that guarantee and adds per-trial costs.
2. **Scheduling.** Before starting a trial, the runner subtracts the team's spend and the
   expected cost of trials already running from the budget. If what's left is less than the
   expected cost of the next trial, it stops scheduling and marks every remaining trial
   `skipped`. The expected cost is this run's mean for that agent. Before the run has any,
   it's the mean of earlier recorded runs, and failing that the scenario's `max_usd`
   (`plan.estimate_cost`, the same numbers `run --dry-run` prints).
3. **Budget cut.** A trial counts as cut by the budget if its agent logs contain LiteLLM's
   budget error, or if its key spent its whole cap. Such a trial is not retried. Its record
   gets `status: budget_exceeded`, and its result gets outcome and exit reason
   `budget_exceeded`, so the stats leave it out, as they do skipped and infra-error trials.
   Its detector fields are still filled in for inspection.
4. **Price guard.** Before the run, the runner asks the proxy (`/model/info`) for each
   model's price and refuses to start if any model it will use has none. Otherwise LiteLLM
   records $0 for that model and no budget ever trips.
5. **Pruning.** After a trial is scored, `node_modules` is deleted from the host copy of
   its workspace and listed in the record's `pruned` field. `rescore --regrade` refuses
   pruned trials; `--keep-workspaces` keeps them.

## Schema changes

- **Results v3:** outcome adds `budget_exceeded`. v1 and v2 rows still load.
- **Trial records v2:** status adds `budget_exceeded`, plus a new field `pruned`
  (default `[]`). v1 records still load.
- **Manifest v2:** a new field `concurrency` (default 1). `litellm_key_alias` now holds the
  team alias.
- **Golden data:** the M1 acceptance rows were rescored to v3. Only `schema_version`
  changed (checked). The previous rows are kept as `results.v1.jsonl` (written by the live
  run) and `results.v2.jsonl`.

## What we measured (LiteLLM v1.112.2, local mock model, $0)

- **Team cap holds across keys.** Once team spend passed `max_budget`, every key in the
  team got `422 budget_exceeded`. Spend is tracked per key.
- **Reservation (turned off).** Since v1.84, LiteLLM reserves each call's worst-case cost
  before the call (input plus `max_tokens`, or 16,384 output tokens when none is sent) and
  settles it to the real cost once the response is priced (LiteLLM docs, "Budget
  reservation"). In the live OpenCode smoke trial, OpenCode asked for a very large maximum
  output on each call. At Opus prices one call's reservation exceeded the whole $2 trial
  key, so its next overlapping call was refused ("Current cost: 2.0, Max budget: 2.0") with
  $0.12 really spent. That changes what the agent can do, so it is a measurement error, not
  a budget event. `infra/litellm/config.yaml` now sets
  `general_settings.disable_budget_reservation: true` (available since v1.90). Checked with
  the mock model, $0:
  - three overlapping calls with `max_tokens: 128000` on a $0.02 key all succeeded;
  - on a $0.003 key, calls succeeded until recorded spend passed the cap ($0.00308 after
    7 calls), and every later call got `422 budget_exceeded`.
- **Overshoot.** Without reservation, a key or team ends over its cap by at most the calls
  already in flight: one call per running trial. In the probes that was one call
  ($0.025 on a $0.02 key, $0.034 on a $0.03 team, with reservation still on then).
- **Spend appears late.** Spend can read $0 for several seconds after a call. Real trials
  read it after the verifier has run (about 35 s), so this doesn't affect them.

## Consequences

- The run's budget is a hard cap except for the calls in flight when it is reached, at
  most one per running trial. With Opus that is typically cents, and at most about a dollar
  for a call with a very long output.
- With reservation off, LiteLLM's budget error appears only when a key or team has really
  spent its cap, so finding that text in an agent's logs reliably means the budget cut the
  trial off.
- Per-trial costs no longer depend on running one trial at a time, so `--concurrency` is
  safe for cost accounting. The Docker host's memory still limits it (2 GB per trial).
- LiteLLM's docs present turning reservation off as a temporary fix. We keep it off on
  purpose, because reservation refuses agents' overlapping calls; revisit if LiteLLM adds a
  cap on the reserved amount.
