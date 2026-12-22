# StackPicks: project status

**As of 2026-12-21, after M4 (multi-agent runs and the cost governor).** This file is updated in place at the end of
every milestone. Its git history is the record of each milestone's state.

## Goal

StackPicks is an open-source tool that measures whether coding agents (Claude Code, Codex
CLI, OpenCode) **mention, pick, install and correctly use** a given library. Every rate comes
with a confidence interval, and every trace is published as open data.

It is for library and devtool maintainers asking "do agents pick us, and can they use us?",
and second for researchers studying agent behaviour. v1 ends with a public dataset (M9):
about 40 scenarios across 5 stacks, three agents, static reports, a GitHub Action and an MCP
server. Full spec: [SPEC.md](SPEC.md).

Two modes:
- **Discovery** (`--category`): an open task such as "add background jobs" with no library
  named. Measures which packages agents mention, pick and install.
- **Directed** (`--package`, M7): the task names the library. Measures correct use.

## Milestones

| Milestone | What | Status | Commit | Live spend |
|---|---|---|---|---|
| M0 | Harbor spike: 3 agents in Docker, LiteLLM budget keys | Done 2026-12-20 | `f13905b` | $0.24 |
| M1 | Walking skeleton: ts-next background jobs, Claude Code, end to end | Done 2026-12-20 | `4bf4774` | $0.96 |
| M2 | Detectors (mention, pick, install) and grader, 20 labelled traces | Done 2026-12-21 | `704c8ff`, `a4bb99e` | $0 |
| M3 | Stats engine: Wilson, Newcombe, Fisher, BH, cluster bootstrap, trial planner | Done 2026-12-21 | `dfe63a6` | $0 |
| M4 | Codex and OpenCode in the runner, scheduling, cost governor, `--dry-run` | Done 2026-12-21, **not yet committed** | – | $10.08 |
| M5 | Scenario library (about 40) | Next | | $0 |
| M6 | Reports and `compare` | Not started | | $0 |
| M7 | GitHub Action, directed mode | Not started | | live |
| M8 | MCP server, skill, open-data export | Not started | | $0 |
| M9 | First public dataset | OG's call on budget and timing | | live |

Live spend so far: about **$11.28** (M0 $0.238; M1 $0.958; M4 $10.08 of its $15 cap: smoke
trials $0.43, acceptance $7.17, Codex re-run $2.10, $0.50 test $0.38). Figures come from
LiteLLM key spend; see [harbor-notes.md](harbor-notes.md).

## What's built

- **Run layer (M0, M1).** Each scenario compiles into a Harbor task and runs in local Docker.
  The agent runs as a non-root user, with CPU, memory and time limits and a network
  allowlist (package registries plus the LiteLLM proxy). Every live run gets its own LiteLLM
  virtual key with a hard `max_budget`. Hidden tests are copied in only after the agent
  exits. Notes: [harbor-notes.md](harbor-notes.md), [prior-art/M0.md](prior-art/M0.md),
  [prior-art/M1.md](prior-art/M1.md).
- **One scenario (M1).** `scenarios/background-jobs/ts-next`: add a weekly digest email to a
  Next.js app. It has 2 prompts x 2 personas, 9 candidate libraries, and a stub entry point
  that the hidden tests call (decision 0002).
- **Detectors and grader (M2).**
  - *Mentioned:* candidate names and aliases in the agent's messages. Ambiguous names (for
    example "agenda") count only inside code spans.
  - *Picked:* a candidate is imported anywhere in the final workspace (an installed one wins
    if there are several). Uses tree-sitter for TS/JS and Go, and Python's `ast`.
  - *Installed:* new direct dependencies from manifests, plus Syft package lists run at
    score time on the saved workspace (decision 0005).
  - *Correct use:* Harbor's verifier runs the hidden tests (decision 0001), and the picked
    package must be imported by code connected to the tested entry point.
  - Proven on 20 hand-labelled traces that you reviewed ([prior-art/M2.md](prior-art/M2.md)).
- **Stats engine (M3).** Library methods are called straight from statsmodels and scipy.
  The only custom code is the cluster bootstrap for pooling prompt phrasings, plus the
  trial planner. Details: [decisions/0007-stats-engine.md](decisions/0007-stats-engine.md),
  walkthrough: [walkthroughs/M3.md](walkthroughs/M3.md).
- **Multi-agent runs and the cost governor (M4).** `stackpicks run` drives Claude Code,
  Codex CLI (0.179.0, `gpt-6.3-astra`) and OpenCode (2.6.4, `claude-opus-5-5`) through
  Harbor; the CLIs are pre-installed in the image at those pins.
  - Trials are shuffled with the run seed and run up to `--concurrency` at a time.
  - Budget: one LiteLLM team per run holds `--budget-usd`; each trial gets its own key with
    `min(max_usd, money left)`. The runner stops scheduling when the money left is less
    than the agent's expected cost and writes the rest as `skipped`. It refuses to start if
    a model has no price. Decision: [0008](decisions/0008-run-budget-team-and-trial-keys.md).
  - `run --dry-run` estimates cost per cell from recorded spend.
  - `node_modules` is deleted from saved workspaces after scoring (`--keep-workspaces` to
    keep it); the proxy log is saved with keys scrubbed.
  - Codex streams over SSE through a custom provider (its WebSocket stalled), and Harbor
    builds with the Docker context's built-in builder (the global one was ~80 s per trial).
  - Notes: [prior-art/M4.md](prior-art/M4.md), [harbor-notes.md](harbor-notes.md) (M4
    section, gotchas 13–17), walkthrough: [walkthroughs/M4.md](walkthroughs/M4.md).
    Recorded runs: `traces/golden/m4/`.

## What should work now

| Check | Command | Expected |
|---|---|---|
| Test suite | `uv run pytest` | 256 passed |
| Lint and types | `uv run ruff check . && uv run pyright` | clean, 0 errors |
| Rescore the M1 run without agents | `uv run stackpicks rescore <run_id>` | reproduces the 5 golden rows |
| Plan a run | `uv run stackpicks plan scenarios/background-jobs/ts-next --target-halfwidth 0.10` | 97 trials, worst case $194.00 |
| Cost estimate, nothing run | `uv run stackpicks run scenarios/background-jobs/ts-next --agents claude-code,codex,opencode --trials 10 --budget-usd 15 --dry-run` | 3 measured cells; about $7 (depends on what is in `runs/`) |
| Runner and budget tests | `uv run pytest tests/test_runner.py tests/test_budget.py` | 41 passed |
| Stats acceptance | `uv run pytest tests/test_stats.py` | 51 passed |
| Walkthroughs | `uvx showboat@0.6.1 verify docs/walkthroughs/M3.md` and `.../M4.md` | exit 0 each |
| Free pipeline check | `uv run stackpicks run scenarios/background-jobs/ts-next --agents oracle --solution reference/croner --trials 3` | 3 × candidate croner, tests pass, $0; setup about 5 s per trial after the first |
| Budget stop | `uv run stackpicks run scenarios/background-jobs/ts-next --agents claude-code --trials 5 --budget-usd 0.5` | 2 trials run, 3 `skipped`, exit 0. **Costs about $0.40**; needs Docker and the keys via `bws run`. |
| Three agents | `uv run stackpicks run scenarios/background-jobs/ts-next --agents claude-code,codex,opencode --trials 10 --budget-usd 13 --concurrency 2` | 30 rows. **Costs about $7.** |

## What doesn't work yet (by design)

- **`plan` still prints only the `max_usd` upper bound;** measured estimates are in
  `run --dry-run`.
- **Reports.** The stats engine isn't connected to any report yet. `run` prints a plain
  terminal table. `compare` prints "arrives in M6".
- **`export`** prints "arrives in M8". Directed mode (`--package`) is M7.
- **Only one scenario and one stack.** Python and Go detection is tested on small sample
  projects only, not on real agent runs.

## Known issues and risks

**Statistics**
- **2 prompts per scenario is too few for pooled intervals.** With 2 phrasings, bootstrap
  coverage falls to about 87% when the phrasings differ a lot. Those intervals are marked
  `reliable: false`. Background-jobs has 2 prompts. **M5 should write about 5 phrasings per
  scenario.**
- **The bootstrap under-covers slightly in one setting:** 92.8% instead of 93% at rate 0.2,
  5 prompts x 20 trials. You accepted it as a known limit with a 92% floor (decision 0007).

**Detection**
- Mention detection is proven on only 11 real agent traces, and only 3 of them mention
  candidates. The 9 oracle traces have no agent messages.
- An agent instruction file (`AGENTS.md`, `CLAUDE.md`) that an agent creates and then
  deletes in the same trial is not recorded.
- For pnpm, yarn, poetry, pip and Go, "direct dependency" comes from the manifest diff,
  because Syft links packages to the project root only for npm and uv.

**Run layer**
- **ATIF:** OpenCode emits only v1. The runner accepts v1 and v2 with Harbor's
  `--atif-allow-major-conversion`; check this again when Harbor makes v2 the default
  (2027-04-01).
- **LiteLLM records $0 for unpriced models.** The runner now refuses to start if a model has
  no price, but `gpt-6.3-astra` is still priced by hand in `infra/litellm/config.yaml`.
- **Budget overshoot.** LiteLLM's budget reservation is off (it refused OpenCode's
  overlapping calls at $0.12 of real spend), so caps are checked against recorded spend and
  a run can overshoot by the calls in flight (decision 0008).
- **Agent timeouts are scored like the agent's own failure.** The 3 Codex timeouts caused
  by the WebSocket stall were scored no_solution (2) and no_library (1). Fixed at the source,
  but a future infrastructure stall would be scored the same way.
- **Setup speed depends on the Docker builder.** Fixed for Harbor's process via
  `BUILDX_BUILDER`; live Codex trials at concurrency 2 still took 41–61 s of setup against
  5–6 s for oracle trials at concurrency 1. Not explained yet.
- **About 50 s of every trial is copying** the workspace out of the agent container and into
  the verifier, plus a 10 s stop grace period per container.
- **Anthropic streams through the proxy sometimes end early** (`TransferEncodingError`,
  8 times in the acceptance run); the agents retried each time.
- **Disk:** the Mac had about 12 GB free during M4; Docker image imports failed at 6.5 GB.
- **Turn limits only work for Claude Code.** For Codex and OpenCode, the key budget and the
  task timeout are the only limits.
- **npm blocks install scripts by default**, so a candidate that needs a native build
  would install broken.
- **Pruned workspaces can't be regraded.** `rescore --regrade` needs `node_modules`; runs
  made without `--keep-workspaces` refuse it.
- **Next.js writes `AGENTS.md` when `next dev` runs.** It appeared in 1 of 5 M1 trials and
  2 of 30 M4 trials (both OpenCode). Recorded per trial, not prevented (decision 0004).
- **Web search under the network allowlist.** It is switched on for `web: on` scenarios,
  but no agent searched in any of the 45 M4 trials, so it is still unproven.

**Housekeeping**
- `.claude/` and `docs/SETUP1.md` are untracked and kept out of commits on purpose.

## Where the spec turned out wrong (so far)

- **ATIF v2:** the spec says "30+ harnesses emit it". In fact only Claude Code, Codex and
  Antigravity do natively (M0).
- **OpenCode is now `@opencode/cli` 2.x**, which runs in Harbor as agent `opencode-v2`
  (M0).
- **Model per agent** was missing from the spec. Now decided and recorded in its table:
  `claude-opus-5-5` for Claude Code and OpenCode, `gpt-6.3-astra` for Codex (2026-12-21).
- **"A LiteLLM virtual key per run"** (M4, cost governor) doesn't give per-trial costs or
  stop one runaway trial. M4 uses a team per run plus a key per trial (decision 0008).
- **Minimum trials for ±20 points is 25, not 24** (M0, M3).
- **The plain two-stage bootstrap over-covers** (95–99%); M3 uses a corrected version
  (decision 0007).
- **StackPicks is a PyPI package**, not an npm package (M0).

## Next: M5, the scenario library

What it adds: about 40 scenarios, 20 categories each on the 2–3 stacks where it makes sense,
across 5 stacks. The spec names two first real test subjects: an i18n scenario with
Shipi18n as a candidate, and a Python X12 parsing scenario with x12sdk as a candidate.

Acceptance, per scenario: at least two reference solutions using different libraries pass
the hidden tests, and the untouched fixture fails them.

Cost: **$0**. Acceptance uses Harbor's oracle agent with reference solutions; no live agent
runs. Each oracle trial takes about 2 minutes now.

**Open questions for you before M5:**
- which categories and stacks come first (the spec lists the count, not the order);
- whether to write about 5 prompt phrasings per scenario (M3 found 2 too few for reliable
  pooled intervals), which is more work per scenario;
- M4 is not committed yet: commit it to `main` locally?
