# StackPicks: project status

**As of 2026-12-21, after M3 (stats engine).** This file is updated in place at the end of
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
| M3 | Stats engine: Wilson, Newcombe, Fisher, BH, cluster bootstrap, trial planner | Done 2026-12-21 | the commit that adds this file | $0 |
| M4 | Codex and OpenCode in the runner, scheduling, cost governor, `--dry-run` | Next | | live |
| M5 | Scenario library (about 40) | Not started | | $0 |
| M6 | Reports and `compare` | Not started | | $0 |
| M7 | GitHub Action, directed mode | Not started | | live |
| M8 | MCP server, skill, open-data export | Not started | | $0 |
| M9 | First public dataset | OG's call on budget and timing | | live |

Live spend so far: about **$1.20** (M0 $0.238; M1 acceptance $0.948 plus a $0.010 Haiku smoke
trial). Figures come from LiteLLM key spend; see [harbor-notes.md](harbor-notes.md).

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

## What should work now

| Check | Command | Expected |
|---|---|---|
| Test suite | `uv run pytest` | 218 passed |
| Lint and types | `uv run ruff check . && uv run pyright` | clean, 0 errors |
| Rescore the M1 run without agents | `uv run stackpicks rescore <run_id>` | reproduces the 5 golden rows |
| Plan a run | `uv run stackpicks plan scenarios/background-jobs/ts-next --target-halfwidth 0.10` | 97 trials, worst case $194.00 |
| Stats acceptance | `uv run pytest tests/test_stats.py` | 51 passed |
| M3 walkthrough | `uvx showboat@0.6.1 verify docs/walkthroughs/M3.md` | exit 0 |
| Live run, Claude Code only | `uv run stackpicks run scenarios/background-jobs/ts-next --agents claude-code --trials 1 --budget-usd 1` | 1 result row. **Costs money**; needs Docker and the LiteLLM key. |

## What doesn't work yet (by design)

- **Codex and OpenCode in `stackpicks run`.** They worked in the M0 spike, but the runner
  only has `claude-code`, `oracle` and `nop`. That's M4.
- **Real cost estimates.** `plan` prints an upper bound from each scenario's `max_usd`. M4
  replaces it with measured averages and adds `--dry-run`.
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
- **Harbor switches to ATIF v2 only on 2027-04-01.** OpenCode emits only v1, so before
  then M4 needs either `--atif-version 1` or a v2 adapter plugin.
- **LiteLLM records $0 for unpriced models, and then the budget never trips.** Every model
  must be priced in `infra/litellm/config.yaml`; Codex's default model needed this in M0.
- **Turn limits only work for Claude Code.** For Codex and OpenCode, the key budget and the
  task timeout are the only limits.
- **npm blocks install scripts by default**, so a candidate that needs a native build
  would install broken.
- **Workspace snapshots are about 520 MB per trial** (mostly `node_modules`). Fine at M1
  scale, but M4's 90-trial runs need them left out.
- **Next.js writes `AGENTS.md` when `next dev` runs.** It appeared in 1 of 5 trials. This
  is recorded per trial, not prevented (decision 0004).
- **Web search under the network allowlist.** It is switched on for `web: on` scenarios,
  but so far that's checked only by the flag being gone from the agent's command line.

**Housekeeping**
- `.claude/` and `docs/SETUP1.md` are untracked and kept out of commits on purpose.

## Where the spec turned out wrong (so far)

- **ATIF v2:** the spec says "30+ harnesses emit it". In fact only Claude Code, Codex and
  Antigravity do natively (M0).
- **OpenCode is now `@opencode/cli` 2.x**, which runs in Harbor as agent `opencode-v2`
  (M0).
- **The spec doesn't choose a model per agent.** M0 used `claude-opus-5-5` for Claude Code
  and OpenCode, and `gpt-6.3-astra` for Codex. This needs a row in "Open decisions".
- **Minimum trials for ±20 points is 25, not 24** (M0, M3).
- **The plain two-stage bootstrap over-covers** (95–99%); M3 uses a corrected version
  (decision 0007).
- **StackPicks is a PyPI package**, not an npm package (M0).

## Next: M4, multi-agent runs and the cost governor

What it adds: Codex and OpenCode in the runner; interleaved scheduling; a concurrency limit;
one LiteLLM key per run with `max_budget`; and `--dry-run` estimates from measured costs.

Acceptance: 3 agents x 1 scenario x 10 trials completes, and a run with a $0.50 key budget
stops cleanly and marks the trials it didn't run as skipped.

M4 spends money. Rough size: 30 trials at the M1 average of about $0.19 per Claude Code
trial gives about $6. That figure is a guess from one agent.

**Open questions for you before M4:**
- the M4 spend cap;
- which model each agent uses (see the spec corrections above).
