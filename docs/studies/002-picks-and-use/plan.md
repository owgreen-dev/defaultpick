# Study 002: which libraries agents pick, and whether they can use them

**Frozen 2027-01-01**, by the commit tagged `study-002-rules`, before the first trial that
counts. The text above "Deviations" is never edited after that.

## Questions

1. When nobody names a library, which one does each agent pick, per task and stack?
2. When the prompt names a library, does the code the agent writes with it work?
3. Do study 001's sign-in and email findings hold under rules fixed in advance?

## Agents

| Agent | Version | Model | Runs |
|---|---|---|---|
| Claude Code | 2.1.358 | `claude-opus-5-6` | A |
| OpenCode | 2.7.0 | `claude-opus-5-6` | A |
| Codex CLI | 0.179.0 | `gpt-6.3-astra` | B |

- Each agent keeps its default settings, because that is what users get. Defaults differ:
  Claude Code asks for medium effort, OpenCode sends none, Codex asks for low. So Claude Code
  vs OpenCode compares two products on one model, not two harnesses under equal settings.
- Codex differs from study 001 in one way: it now has its web search tool (harbor-notes
  gotcha 19).
- Codex runs a different vendor's model, so Codex vs the others mixes agent and model.

## Parts

| Part | What | Trials | Planned | Cap |
|---|---|---|---|---|
| 0a. Search smoke test | 3 agents x 5 on `llm-sdk/ts-next`; not analysed | 15 | $4 | $6 |
| 0b. Pilot | 29 coverage tasks x 3 agents x 1; not analysed | 87 | $21 | $25 |
| *Rules frozen and tagged* | | | | |
| 1. Re-run | `auth/{ts-next, py-fastapi, ts-node-api}`, `email/{ts-next, py-fastapi, go-chi}` x 3 x 10 | 180 | $43 | $48 |
| 2. Coverage | 29 tasks x 3 x 10, in batches | 870 | $209 | $230 |
| 3. Top-up | 10 more trials in each unclear cell | about 150 | $36 | $38 |
| 4. Directed | 10 library-and-stack pairs x 3 x 10 | 300 | $72 | $72 |
| **Total** | | **about 1,602** | **$385** | **$419** |

Planned costs use study 001's mean of $0.24 per trial. OG approves each part before it runs.
A part's cap covers runs A and B together: A runs first and B gets what is left. If the cap
ends a part early, the missing trials are run only if OG raises the cap, and are reported as
missing otherwise.

**The 29 coverage tasks** are all tasks in `scenarios/` except the 12 of study 001 and the
four in `i18n` and `x12-parsing`, where the author maintains a candidate library:

- auth-open: ts-next, py-fastapi, ts-node-api
- background-jobs: ts-next, py-fastapi, go-chi
- caching: ts-node-api, py-fastapi
- http-client: py-fastapi, go-chi
- logging: py-fastapi, go-chi
- orm: ts-next, py-fastapi, go-chi
- pdf-generation: ts-node-api, py-fastapi
- rate-limiting: ts-node-api, go-chi
- realtime: ts-node-api, go-chi
- search: ts-next, py-fastapi
- state-management: ts-next, ts-vite-react
- validation: ts-node-api, ts-vite-react
- vector-search: ts-next, py-fastapi

## Rules

- **Trials per cell:** 10, two for each of the 5 prompt phrasings. Order is the planner's
  interleaved order, seed 20261231.
- **Pilot:** used only to find grading faults and measure cost. Every failing pilot trial is
  read, and faults in our tests are fixed before the freeze. Pilot trials never count.
- **Top-up:** a cell is unclear when the Wilson lower bound of its most common pick is below
  the upper bound of the next one. Picks are the candidate's name, `other_package`, `own_code`
  or `no_solution`. Unclear cells in parts 1 and 2 get 10 more trials, once. If the cap can't
  cover them all, the cells with the largest overlap go first and the rest are reported as
  unclear. Results use all trials in the cell.
- **Stop rule:** if the first coverage batch averages over $0.30 a trial, pause and
  re-estimate with OG.
- **Infrastructure errors** are retried up to twice, then excluded and counted in the report.
- **Works** and **build path** are defined as in study 001's plan. "Works as delivered" is the
  main measure and "works after setup" the second, using setup rules (a) to (h) from there.

## Directed libraries

Each entry is one library on one stack, chosen before any directed trial runs.

- **Five fixed now:** Resend (`email/ts-next`), LaunchDarkly (`feature-flags/ts-next`), and
  Better Auth, Clerk and Supabase (all `auth/ts-next`, so they face the same tests).
- **Five by rule:** rank candidates in the coverage tasks by picks added over the three
  agents. Take the top one from each category until there are five. Skip any library without a
  reference solution that passes our tests. Ties go to the alphabetically first.
- Directed and discovery results are never mixed.
- The report says how the five were chosen. No vendor pays for runs or decides what is
  published.

## Analysis

- Per cell: pick shares and works rates with 95% Wilson intervals.
- Pooled rates: cluster bootstrap, over prompt phrasings within a task and over tasks across
  tasks. Always labelled as pooled.
- Claude Code vs OpenCode: Newcombe intervals, with Benjamini-Hochberg at q = 0.10 for each
  measure.
- Study 001 (Opus 5.5) and study 002 (Opus 5.6) are never pooled. Part 1 is a new
  measurement, not a strict replication: the model and agent versions changed too.

## What it can't show

- A ranking of libraries within about 25 points of each other.
- Changes smaller than about 35 points in one cell.
- Whether web search changes picks, or how much is the model and how much the agent. Claude Code
  and Codex are offered search but have not used it, so results reflect what agents already know.
- Production readiness or security. "Works" means the code passes our tests.

## Settled before the freeze

- [x] Agent versions that know Opus 5.6, in all five images.
- [x] Opus 5.6 served by the proxy under its exact ID.
- [x] Codex is offered web search.
- [x] A web search works through the proxy for each agent, or the plan says it doesn't (0a).
      It is unproven: no agent searched in any of the 87 pilot trials either.
      First try, 2026-12-31 ($4.39): OpenCode's search needs a person to allow it, so it is now
      off (harbor-notes gotcha 23). Claude Code is offered search but didn't use it in 5 trials
      (nor in 240 in study 001), so whether it works is unproven. Codex, with a
      new key ($0.77): 5 of 5 pass, offered search, didn't use it. Searches made inside Codex's
      `exec` tool are now detected (detector 5). Other sites are blocked for all agents, as in study 001.
- [x] Clerk: correct code for the current `@clerk/nextjs` (7.15.3) passes our tests
      (`scenarios/auth/ts-next/reference/clerk-nextjs`).
- [x] Every reference solution of the 35 tasks passes again on the new images ($0,
      2026-12-31). In the first pass 12 tasks lacked a trial that crashed before its sandbox
      started; all 12 passed on a re-run. Cause, found later that day: two trials building the
      same starter folder at once, where the second replaced the first's copy while it was being
      read. Fixed with a lock, and tested (`tests/test_fixture.py`).
- [x] Correct Go code that schedules from a second file counts as using its library (0025).
- [x] Which coverage tasks need the "after setup" check (0b): the three `auth-open` tasks. Not
      `orm`, whose test runs the migration itself.
- [x] Pilot failures read and grading faults fixed (0b, 2026-12-31). 87 of 87 trials valid, 80
      passed, $21.17, $0.24 a trial, about 4 hours. Of the 7 failures, 4 were gaps in our tests
      and 3 the agents' own (decision 0026).
- [x] The top-up rule in code, with tests: `defaultpick topup <runs> --cap-usd N`. Expected
      cost is each cell's own mean per trial; the first cell that doesn't fit ends the list.
- [x] OG confirms the five fixed directed libraries (2027-01-01).

## Deviations

None yet.
