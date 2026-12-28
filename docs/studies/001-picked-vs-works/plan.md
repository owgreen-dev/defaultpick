# Study 001: Picked ≠ works. Pre-registered plan

Written 2026-12-26, before any trial of this study ran. It is committed to git before the
pilot, so the commit hash shows the plan predates the data. Changes after that are listed
under "Deviations" at the end, with dates and reasons, and the plan text above them is
never edited.

Background and related work: [docs/prior-art/M9.md](../../prior-art/M9.md).

## Question

When a coding agent chooses an integration library itself, does the code it writes pass
hidden tests? How does that depend on how it built the integration (vendor SDK, raw HTTP
calls to the provider, its own code)? And with the model held fixed, does the agent harness
change the answer?

## Design

- **Scenarios (12):** email/{ts-next, py-fastapi, go-chi}, auth/{ts-next, py-fastapi,
  ts-node-api}, file-storage/{ts-next, py-fastapi}, llm-sdk/{ts-next, py-fastapi},
  feature-flags/{ts-next, py-fastapi}. These are the scenario versions at this commit,
  discovery mode (no library named), 5 prompt phrasings each, with the personas and web
  setting in each scenario.yaml.
- **Excluded families:** x12-parsing and i18n. The author maintains a candidate library in
  each.
- **Agents and models:**
  - Claude Code and OpenCode, both on `claude-opus-5-5`. This pair isolates the harness.
  - Codex CLI on `gpt-6.3-astra`, a different model, as a reference.
  - Agent versions are pinned in the images and recorded per trial.
- **Runs:**
  - Run A: Claude Code + OpenCode.
  - Run B: Codex.
  - Both use the planner's interleaved order with seed **20261226** and the same
    trials-per-cell rule below.
- **Trials per cell:**
  - A pilot of 1 trial per scenario × agent (36 trials) measures cost only. Pilot trials
    are not analysed.
  - Run A uses the largest N ≤ 25 whose pilot-based cost fits $185 of Anthropic spend.
  - Run B uses the largest N ≤ 25 that fits $50.
  - Each run has a hard `--budget-usd` cap. Trials skipped at the cap stay in the data as
    `skipped`, and the interleaved order spreads any shortfall evenly over cells.
- **Grading:**
  - Harbor's verifier runs each scenario's hidden acceptance tests after the agent exits,
    with fake provider services and no real network.
  - Before the main runs, every reference solution of these 12 scenarios is run through
    the same tests (oracle check, at $0). Each scenario has at least one SDK solution and
    one without the SDK (raw HTTP to the provider, or the agent's own code), so the tests
    can't favour one library.
  - Any reference that fails is fixed, or reported under Deviations, before the main runs.
    A failure caused by the package registry's network is re-run, not counted.
  - Two raw-HTTP references were added to llm-sdk for this check on 2026-12-26.
  - llm-sdk/ts-next's Anthropic, Google and Mistral candidates got the same `api_hosts` as
    py-fastapi had (a missed entry from M7). Without that, the same raw call counted as a
    pick in Python but as own code in TypeScript.

## Definitions (fields of the result schema, v5)

- **Valid trial:** outcome not in {infra_error, skipped, budget_exceeded}. Excluded trials
  are counted and reported for each cell, never silently dropped.
- **Works:** `tests_passed`. For a trial whose outcome is `candidate`, it also requires
  `used_by_check` (the picked library is the code the tests exercised). This matches the
  report's `correct` field.
- **Build path** of a valid trial:
  - `sdk`: outcome `candidate` with `picked_via` = `package`.
  - `http`: outcome `candidate` with `picked_via` = `http` (calls the provider's API hosts
    without its SDK).
  - `other_package`: a library that is not in the scenario's candidate list.
  - `own_code`: outcome `no_library`.
  - `no_solution`: the agent left the task unsolved (counts as not working).

## Measures and analysis

All intervals are 95%. Per-cell rates use Wilson. Every pooled figure is labelled as pooled
and lists the scenarios and stacks it covers. Pooled figures add to the per-scenario tables
and never replace them.

**Q1. Picked vs works (primary, descriptive).** For each scenario × agent:
- Pick share of each candidate and of each other bucket.
- Works rate given picked, per candidate.
- Works rate overall.

The headline table lists, per scenario, the top pick and its works-given-picked rate.

**Q2. Build path (observational).** For each agent and each build path:
- Works rate, pooled over the 12 scenarios with the M3 cluster bootstrap
  (`stats.cluster_bootstrap`), with **scenario** as the cluster.
- Per-scenario Wilson rates alongside.
- A path seen in fewer than 5 scenarios gets the `reliable: false` flag.

The agent chooses the path, so differences are associations, not effects of the path.

**Q3. Harness vs model.** Claude Code vs OpenCode, per scenario:
- (a) Works rate: Newcombe interval for the difference, with Fisher's exact or the score
  test (`stats.compare`).
- (b) Share of the scenario's overall top pick, tested the same way.

Benjamini–Hochberg at q = 0.10 across the 12 scenarios, separately for (a) and (b). Also
reported:
- each agent's pooled works rate (cluster bootstrap over scenarios);
- web-search rate, turns and cost.

Codex is shown alongside as a reference, not tested against.

**Q4. Side measures.**
- Share of trials that searched the web.
- Mean turns.
- Mean cost per valid trial.
- Cost per working trial: total USD ÷ trials that work, per agent and scenario.
- Packages installed that aren't candidates (`other_installed`), with any that don't exist
  on the registry flagged by hand.

## Predictions (stated before the data)

1. Raw-HTTP builds work less often than SDK builds, for every agent that uses both paths
   (cf. Fern, n=6).
2. With the model fixed, Claude Code and OpenCode differ significantly in works rate (after
   BH) in at most 3 of 12 scenarios (cf. Vals.ai: within about 6 points on general tasks).
3. Claude Code builds with its own code more often than Codex (cf. Armature: 19% vs 10%).
4. In at least one scenario, the most-picked provider works in under 80% of the trials that
   picked it.

Each is reported as supported or not, with its interval, whatever the outcome.

## What will be published

- Every valid and excluded trial: results JSONL plus ATIF trajectories via
  `stackpicks export` (0 gitleaks findings).
- The analysis output of `stackpicks study`.
- This plan.
- License CC BY 4.0, credit "OG Green / StackPicks".

## Limits known in advance

- One model per vendor, one version of each agent, December 2026.
- Synthetic fixtures with fake providers: works means "passes these tests", not production
  readiness.
- 20–25 trials per cell gives intervals of about ±20 points per cell. Pooled figures are
  tighter but cover different stacks.
- Codex runs on a different model, so Codex vs Claude Code mixes harness and model.

## Deviations

- **2026-12-26, pilot (before any main-run data).** The pilot spent $5.46. 16 of its 24
  Claude Code and OpenCode trials failed at $0 because the Anthropic account's own monthly
  spend limit (then about $20) was reached; Codex ran all 12. Pilot costs therefore rest on
  4 Claude Code trials ($0.294 mean), 4 OpenCode trials ($0.393) and 12 Codex trials
  ($0.226). One round of Run A (12 scenarios × 2 agents) costs about $8.24, and one round of
  Run B about $2.72. The runner now stops a provider's trials at its first usage-limit
  error instead of retrying them (commit 41e7762).
- **2026-12-26, Run A size.** The rule above gives N = 22 ($185 / $8.24). Run A uses
  **N = 20** instead, with a hard cap of `--budget-usd 170`, to stay inside the account's
  December limit with a margin. Decided by OG before any main-run data.
- **2026-12-26, Run B size.** **N = 18** by the rule above ($50 / $2.72), hard cap
  `--budget-usd 50`.
- **2026-12-27, grading fixes after reading Run A's failures (decided by OG before any
  regrade; written here before the regrade runs).** A review of all 167 Run A trials marked
  as not working found that most failures came from the grading, not the agents. These
  changes apply to every trial of Run A and Run B, and the report says they were made
  after seeing Run A's failures.
  1. **Leak check.** A workspace file counts as a leaked hidden test only if its content
     matches a hidden-acceptance file (same SHA-256) or contains the scenario's canary. A
     matching file name alone no longer counts: agents name their own tests
     `test_auth.py` or `test_attachments.py`, the same as the hidden ones. 49 Run A trials
     whose hidden tests passed were failed by name alone.
  2. **Email verifier.** The fake SMTP server accepts STARTTLS, as every real provider
     does. When the agent's own `.env.example` gives a value for a setting its code reads
     (for example `EMAIL_BACKEND=smtp`), the verifier uses that value. A setting with no
     value written down by the agent is not guessed, and code that then sends nothing
     still fails.
  3. **Second rate, "works after setup".** "Works" (as delivered) stays the primary
     measure. For trials that don't work as delivered, the verifier also runs the agent's
     own setup step on the empty database and runs the hidden tests again. The setup step
     is the first of these that exists, and only that one:
     (a) a `package.json` script whose name contains `migrat`, or is `db:push`,
     `db:setup` or `db:init`; (b) `prisma migrate deploy` when `prisma/schema.prisma`
     exists; (c) `drizzle-kit migrate` when a `drizzle.config.*` exists; (d)
     `alembic upgrade head` when `alembic.ini` exists; (e) every `*.sql` file under `db/`,
     `migrations/` or `sql/`, plus a top-level `schema.sql`, applied with `psql` in path
     order. 65 Run A auth trials failed with "table does not exist" after putting their
     tables in such a step.
  4. **Build paths.** Outcome `no_solution` used to cover every failed trial that added no
     library, so own code that failed was counted as "no solution" and `own_code` worked
     100% by definition. `no_solution` now means the agent left the scenario's entry file
     unchanged from the fixture. A changed entry file with no library is `own_code`,
     whether or not it works.
  5. **Regrade.** Every Run A and Run B trial is re-scored with these rules. Hidden tests
     are re-run on the saved workspace after its dependencies are reinstalled from the
     agent's own lockfile, because the runner deleted them after scoring to save disk.
- **2026-12-27, Run B interrupted.** The Mac ran out of memory after 28 of Run B's 216
  trials ($6.13). The remaining trials are run by resuming the same run (same plan and
  seed, cap reduced by the spend so far), not by starting a new one.
- **2026-12-27, two grading rules changed (decided by OG, before any regrade ran).** Both
  come from checking the rules above against Run A's saved workspaces.
  1. **`.env.example` values are not used** (replaces the second and third sentences of
     item 2 above). The rule would rescue none of Run A's failing email trials: no failing
     Python or Go trial has a `.env.example`, and the 7 failing Next.js trials that have
     one set the transport to `console`, which only logs the email. It could also turn 2
     passing Next.js trials into failures. `.env.example` holds local development values,
     so it is not evidence of the production setting. A switch the verifier has no value
     for stays unset, as in the original grading. The STARTTLS fix stays.
  2. **A sixth setup step** (added after (e) in item 3): (f) the first
     `python -m app.<module> [argument]` command in the agent's `README.md` whose line,
     module or argument names a table, schema, migration or database set-up, run once from
     the workspace. As before, only the first step that exists runs. Rules (a) to (e)
     match npm scripts and SQL files, but 13 of the 19 failing auth/py-fastapi trials put
     their set-up in a documented Python command instead, so without (f) Python would look
     worse than TypeScript because of our rules.
- **2026-12-27, Run B concurrency.** Run B resumes at `--concurrency 1` instead of 2,
  because the Mac ran out of memory at 2. Trial order, seed and cap are unchanged.
- **2026-12-27, one more setup rule and three verifier fixes (decided by OG after seeing
  results; written here before any of them was built or run).** By then every non-auth
  trial of both runs had been regraded, and 7 of Run B's 54 auth trials. Among trials that
  were failing, all four changes help only Run B (Codex): Run A's remaining non-auth
  failures don't come from these gaps, and rule (g) matches none of its trials. The report
  must say this next to any comparison between the runs. The changes apply to both runs,
  and all email and auth trials of both are regraded with them.
  1. **A seventh setup step** (after (f)): (g) the first `psql ... -f <file>.sql` command
     in the agent's `README.md`, applied once. As before, only the first step that exists
     runs. 9 failing Run B auth trials document this command for a file outside the folders
     of rule (e), such as `app/auth.sql`.
  2. **A fake server that isn't ready.** The start-up scripts printed "not ready" and the
     hidden tests ran anyway, so the agent was blamed for our server. Such a trial is now
     not graded and is run again. It hit 1 regraded trial (email-py-fastapi-codex-008).
  3. **Mail over direct TLS.** The fake mail server also accepts connections that start
     with TLS (what providers offer on port 465), on the same port as STARTTLS. 3 Run B
     trials failed only because of this.
  4. **App address in the email scenarios.** Settings such as `APP_URL` get an `https://`
     address instead of `http://localhost:3000`, because the verifier runs the code as
     production. 2 Run B trials refuse to send with a plain `http://` address.
- **2026-12-28, an eighth setup rule for app start-up code (decided by OG after seeing
  results; written here before it was built or run).** By then both runs were fully
  regraded with rules (a) to (g). The rule can help only Run A: 5 of its failing trials
  (auth-py-fastapi claude-code-002, 012, 018 and opencode-006, and
  feature-flags-py-fastapi-opencode-011) and none of Run B's. The report must say this
  next to any comparison between the runs.
  - **Why.** These trials create their tables, open their connection pool or load their
    flags in FastAPI's start-up code, which runs whenever the app is served. The hidden
    tests import the module and call its functions without starting the app, so that code
    never ran.
  - **Rule (h).** When a trial fails as delivered, rules (a) to (g) find nothing, and
    `app/main.py` has start-up code (`lifespan`, `on_event` or `add_event_handler`), the
    hidden tests run again with every call made inside the app's own start-up, in the same
    process. Running the start-up once beforehand would not be enough, because two of the
    trials keep what they set up in memory.
  - **What it counts for.** Only "works after setup"; "works as delivered" is unchanged.
    That second rate now also covers feature-flags/py-fastapi, where (h) is the only rule.
  - **Scope.** Python auth and feature flags, in both runs. A scan of every saved
    workspace found no other failing trial with start-up code (`instrumentation.ts` was
    checked for Next.js).
