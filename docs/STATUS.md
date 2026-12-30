# DefaultPick: project status

**As of 2026-12-29, M9 is done: study 001 is published, and so v1's milestones are complete.** This file is updated in place at the end of
every milestone. Its git history is the record of each milestone's state.

## Goal

DefaultPick is an open-source tool that measures whether coding agents (Claude Code, Codex
CLI, OpenCode) **mention, pick, install and correctly use** a given library. Every rate comes
with a confidence interval, and every trace is published as open data.

It is for library and devtool maintainers asking "do agents pick us, and can they use us?",
and second for researchers studying agent behaviour. v1 ends with a public dataset (M9):
45 scenarios across 5 stacks, three agents, static reports, a GitHub Action and an MCP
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
| M4 | Codex and OpenCode in the runner, scheduling, cost governor, `--dry-run` | Done 2026-12-21 | `46db4bd` | $10.08 |
| M5 | Scenario library: 45 scenarios, 5 stacks, 19 categories | Done 2026-12-23 | `dff9f17` (tier 1), `147b478` | $0 |
| M6 | Reports, badge and `compare` | Done 2026-12-23 | `38204c6` | $0 |
| M7 | GitHub Action, directed mode, picks via HTTP | Done 2026-12-24 | `f228b34`, `c8b11b3`, `749e265`, `aa5f6e2`, `43fd1d2` | $13.59 |
| M8 | MCP server, skill, open-data export | Done 2026-12-25 | `eb90bf8` | $0 |
| M9 | First public dataset: study 001, 12 scenarios, 696 trials | Done 2026-12-29 | `4248e2d` to `ce9b639` | $172.30 |

Live spend so far: about **$197.17** (M9 $172.30: pilot $5.46, Run A $120.25, Run B $46.59;
M0 $0.238; M1 $0.958; M4 $10.08 of its $15 cap: smoke
trials $0.43, acceptance $7.17, Codex re-run $2.10, $0.50 test $0.38; M7 $13.59 of its $15
cap: GitHub Haiku check $0.02, Action acceptance $2.57, local croner-directed Codex and
OpenCode $2.77, local discovery $8.24; M8 $0). Figures come from
LiteLLM key spend; see [harbor-notes.md](harbor-notes.md). M8's acceptance check used about
$0.003 of Claude usage for the Claude Code client itself, outside LiteLLM.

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
- **Multi-agent runs and the cost governor (M4).** `defaultpick run` drives Claude Code,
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
- **Scenario library (M5).** 45 scenarios in `scenarios/<category>/<stack>/`: py-fastapi 15,
  ts-next 12, ts-node-api 8, go-chi 7, ts-vite-react 3. 19 categories in three tiers; auth
  has two families (`auth` with a stub contract, `auth-open` without), so there are 20
  folders. Each has 5 prompt phrasings that never name a candidate, a ranked candidate list,
  3–8 reference solutions and a hidden verifier. 155 references and 427 candidates in all.
  Category choices and per-category notes: [prior-art/M5.md](prior-art/M5.md).
  - *Fixtures:* one base app per stack plus a per-scenario overlay holding the stub the
    tests call (schema v3, [decision 0010](decisions/0010-scenario-v3-fixture-overlays.md));
    stack images keep dependencies in the workspace ([0009](decisions/0009-stack-images-keep-dependencies-in-the-workspace.md)).
  - *Offline stand-ins in the verifier*, so code for a hosted provider can pass with no
    network: fake email providers ([0011](decisions/0011-email-verifier-fake-providers.md)),
    five auth emulators with compat shims for Clerk and Auth0 ([0014](decisions/0014-auth-scenarios.md)),
    Postgres (with pgvector), Redis-compatible cache stores, S3, Vercel Blob and Supabase
    Storage, LLM API fakes, a LaunchDarkly Relay Proxy, Meilisearch, and Debian Chromium
    plus Pango for PDFs and i18n ([0013](decisions/0013-i18n-scenarios-real-browser.md)).
    Hostname-pinned SDKs reach them through Caddy with a locally trusted CA.
  - *`envfill`* (`scenarios/_shared/envfill/`) gives the agent's code dummy values for the
    provider settings it reads; copies in each scenario are kept byte-equal by a test.
  - *Acceptance evidence:* `traces/golden/m5/library-check.jsonl`, 200 oracle and nop
    trials at $0, checked by `tests/test_library_check.py`. Walkthrough:
    [walkthroughs/M5.md](walkthroughs/M5.md).
- **Reports (M6).** `defaultpick.report` turns result rows into a `Report` (schema in
  `defaultpick.schemas`, `REPORT_SCHEMA_VERSION = 1`, [decision 0015](decisions/0015-report-schema-and-badge.md)).
  - *Cells:* one per (scenario, agent), plus an "all agents" cell when a scenario has more
    than one agent. Stacks are never pooled. `infra_error`, `skipped` and `budget_exceeded`
    trials are counted but not rated.
  - *Package rows:* each candidate with any mention, pick or install gets mentioned, picked,
    installed and correct use (Wilson intervals), the three conditional stages, and pick and
    correct-use rates pooled over prompts (the M3 cluster bootstrap, seed 0). Other-package,
    no-library and no-solution buckets make the picks add up to the valid trials.
  - *Renderers:* terminal (rich), JSON, Markdown and one self-contained HTML file (Jinja2,
    inline CSS, no scripts or external assets). `defaultpick report <run> --format ...`.
  - *Badge:* a shields.io endpoint JSON for one package in one scenario, pooled over the
    run's agents and prompts (decided with OG on 2026-12-23); grey when fewer than 5
    prompts.
  - *Compare:* `defaultpick compare <run_a> <run_b>` matches cells by (scenario, agent) and
    compares tests passed, plus picks and correct use per package: Newcombe interval, Fisher
    or score test, Benjamini–Hochberg at q = 0.10. A regression is a drop of at least
    `--min-drop` (10 points) whose interval is below zero and which BH keeps.
    `--fail-on-regression` exits 1.
  - *Acceptance:* 10 syrupy snapshots in `tests/__snapshots__/test_report_render/`, built
    from `traces/golden/m4` (live, with mentions) and the M5 library record. Library choices:
    [prior-art/M6.md](prior-art/M6.md). Walkthrough: [walkthroughs/M6.md](walkthroughs/M6.md).

- **M7: directed mode, the GitHub Action, picks via HTTP.**
  - *Directed mode:* `defaultpick run <scenario> --package <name>` gives every prompt a
    directed twin that names the package (decision 0016). Results, records and manifests
    carry `target`; report cells, badges and `compare` keep directed and discovery apart.
    A directed-only badge shows correct use.
  - *The Action* ([action/action.yml](../action/action.yml), logic in
    [action/run.sh](../action/run.sh)): composite, every third-party action pinned by SHA,
    no secrets as inputs. It installs DefaultPick with uv, runs the matrix under
    `budget-usd`, writes the report to the job summary, compares with the previous run
    from the Actions cache, feeds github-action-benchmark (skipped when there is nothing to
    record) and sets badge outputs. A run where every trial is an infra error fails the
    job. Example workflow with Bitwarden's sm-action: [action/example](../action/example).
  - *Linux:* agents reach the LiteLLM proxy on Docker's bridge gateway IP
    ([infra/litellm/compose.linux.yaml](../infra/litellm/compose.linux.yaml)); macOS keeps
    `host.docker.internal`.
  - *Picks via HTTP:* code that calls a candidate's API hosts without importing its
    package counts as a pick with `picked_via: "http"` (decision 0017; result schema v5,
    report schema v3, scenario schema v4). Reports and badges show the share.
  - *Acceptance:* the Action ran on `workflow_dispatch` in the private sample repo
    owgreen-dev/stackpicks-sample with a $5 budget, twice: runs
    [51679607166](https://github.com/owgreen-dev/stackpicks-sample/actions/runs/51679607166)
    ($1.22) and
    [51682781559](https://github.com/owgreen-dev/stackpicks-sample/actions/runs/51682781559)
    ($1.35, summary includes the comparison, 0 regressions). Recorded in
    `traces/golden/m7/action-acceptance-1` and `-2`. Walkthrough:
    [walkthroughs/M7.md](walkthroughs/M7.md); choices: [prior-art/M7.md](prior-art/M7.md).
- **Agent-native access and open data (M8, decision 0018).**
  - *MCP server* ([src/defaultpick/mcp_server.py](../src/defaultpick/mcp_server.py)):
    `uv run defaultpick mcp` serves `plan_run`, `estimate_cost`, `run`, `get_report` and
    `study_results` over stdio with the official `mcp` SDK 2.4.1. All are read-only and spend nothing;
    `run` is a dry run that returns the exact live command. Scenario and run arguments are
    confined to `scenarios/`, the runs folder and `traces/golden/`, and refusals come back
    with the reason. Config for Claude Code:
    [infra/mcp/claude-code.json](../infra/mcp/claude-code.json).
  - *Skill:* [skills/defaultpick/SKILL.md](../skills/defaultpick/SKILL.md), Agent Skills
    format, validated by the reference `agentskills validate` and by
    `tests/test_skill.py`, which also checks that every command the skill shows exists.
  - *Export* ([src/defaultpick/export.py](../src/defaultpick/export.py)):
    `defaultpick export <run> --out <dir>` writes `results.jsonl`, each trial's ATIF-v1
    (validated against Harbor's model) and ATIF-v2 files, a dataset card, a CC BY 4.0
    notice and a manifest (`ExportManifest` v1). It builds in a staging folder, scrubs local
    paths, stops on any hidden-test canary, and publishes only after `gitleaks dir` finds
    nothing in the exact files.
  - *Acceptance:* headless Claude Code 2.1.358, limited to the four DefaultPick tools,
    called `estimate_cost` and reported a $2.30 dry-run estimate for 10 trials of
    background-jobs/ts-next, with $0 spent (recorded in
    `traces/golden/m8/mcp-acceptance`). All 10 golden runs export with 0 gitleaks findings.
    Walkthrough: [walkthroughs/M8.md](walkthroughs/M8.md); choices:
    [prior-art/M8.md](prior-art/M8.md).

- **Study 001: picked vs works (M9, decisions 0019 and 0020).**
  - *Report:* [studies/001-picked-vs-works/report.md](studies/001-picked-vs-works/report.md).
    Works as delivered: Claude Code 185 of 240, OpenCode 182 of 240, Codex 181 of
    216. After the agent's own set-up step or start-up code: 213, 218 and 215.
  - *Plan:* [plan.md](studies/001-picked-vs-works/plan.md), committed before the data, with
    every later change dated. Several grading changes came after seeing results.
  - *Tables and rows:* `studies/001-picked-vs-works/results/`; `results.original.jsonl`
    keeps the first grading.
  - *New commands:* `defaultpick study` (tables), `regrade` (re-runs hidden tests on saved
    workspaces, $0) and `run --resume`. Walkthrough: [walkthroughs/M9.md](walkthroughs/M9.md).

- **PyPI package ([decision 0022](decisions/0022-pypi-package-carries-its-data.md)).** 0.1.0 and
  0.1.1 were published under the old name, StackPicks, on 2026-12-29 and 2026-12-30. [defaultpick
  0.2.0](https://pypi.org/project/defaultpick/) followed on 2026-12-30 ([decision 0023](decisions/0023-renamed-to-defaultpick.md)).
  The package carries the scenarios, starter apps, images, proxy config and recorded results,
  so it works without the repo. Scenario ids work from any folder; `defaultpick scenarios`
  lists them. [release.yml](../.github/workflows/release.yml) publishes when a version tag is
  pushed, through PyPI Trusted Publishing.

- **Study results over MCP ([decision 0024](decisions/0024-study-results-over-mcp.md)).** The
  `study_results` tool answers "which library do agents pick for X, and does it work?" from
  study 001, with its caveats. Names and counts are shared with the results page
  ([src/defaultpick/published.py](../src/defaultpick/published.py)). Walkthrough:
  [walkthroughs/study-results-mcp.md](walkthroughs/study-results-mcp.md).
- **MCP Registry listing** ([server.json](../server.json)): `io.github.owgreen-dev/defaultpick`
  0.3.0 went live on 2026-12-30, after defaultpick 0.3.0 reached PyPI, and is active in the
  [registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=defaultpick). A
  listed version can't be edited, so each release needs its own listing.

- **Results page** ([web/](../web/)). One static page built from study 001's `study.json`, with
  no trackers or outside files. [pages.yml](../.github/workflows/pages.yml) publishes it to
  https://owgreen-dev.github.io/defaultpick/ when `web/` or the results change on `main`, once
  GitHub Pages is switched on.

## What should work now

| Check | Command | Expected |
|---|---|---|
| Test suite | `uv run pytest` | 1499 passed, 33 skipped |
| Results page, $0 | `uv run python web/build.py --out dist/web` | writes `dist/web/index.html`; open it in a browser |
| Package contents | `uv run pytest tests/test_package.py` | 16 passed |
| Study tables from the recorded rows, $0 | `uv run defaultpick study docs/studies/001-picked-vs-works/results/run-a docs/studies/001-picked-vs-works/results/run-b --out /tmp/sp-study` | `36 cells, 696 trials from 2 run(s)` |
| Lint and types | `uv run ruff check . && uv run pyright` | clean, 0 errors |
| Rescore the M1 run without agents | `uv run defaultpick rescore <run_id>` | reproduces the 5 golden rows |
| Plan a run | `uv run defaultpick plan scenarios/background-jobs/ts-next --target-halfwidth 0.10` | 97 trials, worst case $194.00 |
| Cost estimate, nothing run | `uv run defaultpick run scenarios/background-jobs/ts-next --agents claude-code,codex,opencode --trials 10 --budget-usd 15 --dry-run` | 3 measured cells; about $7 (depends on what is in `runs/`) |
| Runner and budget tests | `uv run pytest tests/test_runner.py tests/test_budget.py` | 54 passed |
| Stats acceptance | `uv run pytest tests/test_stats.py` | 51 passed |
| Walkthroughs | `uvx showboat@0.6.1 verify docs/walkthroughs/M3.md` (and `M4.md` to `M9.md`) | exit 0 each |
| Report acceptance (M6), snapshots | `uv run pytest tests/test_report_model.py tests/test_compare.py tests/test_report_render.py tests/test_cli_reports.py` | 53 passed |
| M7 tests (Action, directed, benchmark, picks via HTTP) | `uv run pytest tests/test_action.py tests/test_directed.py tests/test_report_directed.py tests/test_benchmark.py tests/test_detect_http.py tests/test_report_http.py` | 172 passed |
| Directed dry run, nothing run | `uv run defaultpick run scenarios/background-jobs/ts-next --agents claude-code --trials 5 --budget-usd 5 --package croner --dry-run` | `directed: croner (every prompt names it)`, an estimate within $5 (depends on `runs/`) |
| Directed badge from the Action run, $0 | `uv run defaultpick report traces/golden/m7/action-acceptance-1 --format badge --scenario background-jobs/ts-next --package croner` | `agent correct-use · background-jobs · ts-next`, `80% ± 29` |
| Compare the two Action runs, $0 | `uv run defaultpick compare traces/golden/m7/action-acceptance-1 traces/golden/m7/action-acceptance-2` | `Regressions: 0` |
| Picks via HTTP, $0 | `uv run defaultpick report traces/golden/m7/discovery-claude-code --format badge --scenario email/ts-next --package resend` | `100% ± 22 (100% via HTTP)` |
| The Action on GitHub | Actions tab of owgreen-dev/stackpicks-sample → DefaultPick → Run workflow (scenario, agents, trials, budget, package) | job summary with the report and, from the second run, the comparison. **Costs about $1.20 for 5 Opus trials.** |
| Report on the M4 run, $0 | `uv run defaultpick report traces/golden/m4/acceptance-3agents --format markdown` | a section per scenario with a table per agent and one for all agents (also `terminal`, `json`, `html`) |
| Badge JSON, $0 | `uv run defaultpick report traces/golden/m4/acceptance-3agents --format badge --scenario background-jobs/ts-next --package croner` | message `23% ± 41`, colour `lightgrey` (only 2 prompts in that run) |
| Compare two runs, $0 | `uv run defaultpick compare traces/golden/m4/acceptance-3agents traces/golden/m4/codex-http` | Codex rows only; claude-code and opencode listed as only in A; `Regressions: 0` |
| Library acceptance (M5), from the recorded run | `uv run pytest tests/test_library_check.py` | 47 passed |
| Re-check scenarios and update the record, $0 | `uv run defaultpick check-library scenarios/validation/ts-node-api` | `validation/ts-node-api ok`, `1 of 1 scenarios pass`; about 4 minutes. No arguments = all 45 (the first full run took 3 h 20 min at `--lanes 2`) |
| One reference through the verifier, $0 | `uv run defaultpick run scenarios/feature-flags/py-fastapi --agents oracle --solution reference/launchdarkly --trials 1` | 1 × candidate `launchdarkly-server-sdk`, tests pass; a few minutes (verifier image build on first use) |
| The untouched fixture fails, $0 | `uv run defaultpick run scenarios/feature-flags/py-fastapi --agents nop --trials 1` | 1 × no_solution, tests fail |
| M8 tests (MCP server, export, skill, smoke) | `uv run pytest tests/test_mcp_server.py tests/test_export.py tests/test_skill.py tests/test_smoke.py` | 73 passed |
| MCP server over stdio, $0 | add `infra/mcp/claude-code.json` to an MCP client (Claude Code: `--mcp-config infra/mcp/claude-code.json`) and ask for a dry-run estimate | the client calls `estimate_cost`; `spent_usd: 0` |
| Study results over MCP, $0 | `uv run pytest tests/test_study_results.py tests/test_registry.py`, or ask an MCP client which email library agents pick | all pass; Resend: 83 of 174 builds, 73 of those worked |
| Export a recorded run, $0 | `uv run defaultpick export traces/golden/m7/discovery-codex-opencode --out /tmp/sp-export` | `exported 20 results and 20 trajectories (0 trials without one) ...; 0 gitleaks findings (8.30.1)`; needs the gitleaks binary |
| Export study 001, $0 (needs the local `runs/`) | `uv run defaultpick export 2026-12-27T08-52-29Z-73c1 --out /tmp/sp-b --reviewed docs/studies/001-picked-vs-works/reviewed-findings.jsonl` | `exported 216 results and 216 trajectories ...; 0 gitleaks findings (8.30.1), 1 reviewed values redacted` |
| Skill validator | `uvx --from skills-ref@0.1.1 agentskills validate skills/defaultpick` | `Valid skill: skills/defaultpick` |
| Free pipeline check | `uv run defaultpick run scenarios/background-jobs/ts-next --agents oracle --solution reference/croner --trials 3` | 3 × candidate croner, tests pass, $0; setup about 5 s per trial after the first |
| Budget stop | `uv run defaultpick run scenarios/background-jobs/ts-next --agents claude-code --trials 5 --budget-usd 0.5` | 2 trials run, 3 `skipped`, exit 0. **Costs about $0.40**; needs Docker and the keys via `bws run`. |
| Three agents | `uv run defaultpick run scenarios/background-jobs/ts-next --agents claude-code,codex,opencode --trials 10 --budget-usd 13 --concurrency 2` | 30 rows. **Costs about $7.** |

## What doesn't work yet (by design)

- **`plan` still prints only the `max_usd` upper bound;** measured estimates are in
  `run --dry-run`.
- **`run` still prints its short M1 table.** Use `defaultpick report <run>` for the full
  report.
- **The MCP server can't start live runs** (decided with OG). Its `run` tool returns the
  command for a person to run.
- **Export publishes nothing by itself.** It writes a local folder; uploading it (Hugging
  Face, Zenodo, a release) is a separate, public step for OG. The generated card names no
  repository URL yet; study 001's own card does.
- **Exports don't contain the agents' final code,** so a reader can't rerun the hidden
  tests from an export alone (decided with OG: no workspaces).
- **Live agents have run 14 of 45 scenarios:** the 12 of study 001, plus
  background-jobs/ts-next and orm/py-fastapi. The other 31 have been run only by the oracle
  and nop agents. Python pick detection now works on real agent runs (orm/py-fastapi);
  Go has live runs for email only (study 001).
- **The Action writes badge values as step outputs, not to a gist.** Publishing a badge
  needs a token, and the Action takes no secrets as inputs; a workflow can pass the outputs
  to a gist step itself.

## Known issues and risks

**Statistics**
- **Prompt phrasings:** all 45 scenarios now have 5 (M3 found 2 too few: about 87% coverage).
  Intervals pooled over fewer than 5 phrasings (`MIN_RELIABLE_PROMPTS`) are marked `reliable: false`.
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
- **`rescore --regrade` needs `node_modules`** and refuses pruned workspaces. Use
  `defaultpick regrade`, which reinstalls dependencies from the agent's lockfile (M9).
- **Memory:** the Mac ran out of memory twice with two trials at a time (M9). Use
  `--concurrency 1` for long runs.
- **Next.js writes `AGENTS.md` when `next dev` runs.** It appeared in 1 of 5 M1 trials and
  2 of 30 M4 trials (both OpenCode). Recorded per trial, not prevented (decision 0004).
- **Web search under the network allowlist.** It is switched on for `web: on` scenarios,
  but no agent searched in any of the 45 M4 trials, so it is still unproven.

**Scenario library (M5)**
- **Pick-only providers.** Hosted services with no usable stand-in are measured for mention
  and pick, but correct use always fails: for example Pinecone, Qdrant server and the Chroma
  JS client; Typesense, Elasticsearch and Algolia; PostHog, Statsig, ConfigCat, Flagsmith and
  Unleash flags; UploadThing, GCS, Azure Blob, R2 and Cloudinary; Cohere; Python `pdfkit`
  (needs the wkhtmltopdf binary). Pass rates understate hosted-SDK correctness for these.
- **Contracts steer a little.** A stub with a fixed signature nudges agents toward its
  shape (for example email/password in `auth`). `auth-open` measures picks without the stub
  but checks only that a route is protected, not that sign-in works.
- **Assumptions inside tests:**
  - LaunchDarkly targeting expects the user's plan as a `plan` attribute.
  - The Supabase stand-ins accept only the local-project URL shape.
  - Playwright must be 1.66.x, whose browser revision the image links to Debian's Chromium.
  - `@clerk/nextjs` 7.x is newer than the Clerk emulator documents and has no reference.
- **Stand-ins can drift from the real services.** Clerk and Auth0 pass only through compat
  shims. Upstream drafts in `docs/upstream-drafts/`: clerk-emulator, simulacrum-auth0 and
  upstash-redis-server are **drafts, not posted** (post outside weekday 8am–5pm); the
  emulate S3 fix was posted as vercel-labs/emulate#567 on 2026-12-23.
- **pgvector is proven by a spike only.** Debian bookworm has no pgvector package, so the
  verifiers copy it from the pinned `pgvector/pgvector:1.0.0-pg15-bookworm` image; no
  reference solution uses it. (The first full run caught the missing package: every
  vector-search trial was an infra error until the fix.)
- **The recorded check can go stale.** `tests/test_library_check.py` fails when a scenario
  or reference is added without a recorded trial, but not when an existing one changes;
  re-record with `defaultpick check-library <dirs>` after changing tests, overlays or
  stand-ins. The `envfill` docstring changed after
  the run (comment only).
- **Verifier images are large and slow to build the first time** (auth starts five
  emulators; pdf images carry Chromium; file-storage builds Supabase Storage).
- **Walkthrough counts drift.** M4's walkthrough counts the tests in two files; M5 added 2,
  so its output was refreshed with `showboat verify --output` (41 → 43 passed). M5's
  walkthrough counts the whole suite, so M6 refreshed it the same way (958 → 1009 passed).
- **One unexplained pytest stall** (2026-12-23): a run sat at 92% CPU for 19 minutes with no
  output and was stopped. The next four runs finished in about 34 s; not reproduced.

**Reports (M6)**
- **Golden runs are thin for pooled rates.** The M4 runs used 2 prompt phrasings, so every
  pooled interval in them is marked unreliable and very wide (the croner badge is
  `23% ± 41`). Real badges need runs with all 5 phrasings.
- **The M5 snapshot tests shape, not covariates.** The library record keeps only stable
  fields; the report fills the rest with neutral values (no mentions, 0 tokens).
- **`compare` doesn't compare mentions, installs or cost**, only tests passed, picks and
  correct use. Cells that exist in only one run are listed, not compared.
- **An existing test changed:** `tests/test_smoke.py` checked that `compare` printed
  "arrives in M6"; it now checks the same stub message on `export` ("M8").

**M7: Action, Linux and picks via HTTP**
- **Every live M7 run is in the golden data.** The two local Codex/OpenCode runs are in
  `traces/golden/m7/directed-codex-opencode` (from `runs/2026-12-24T23-33-25Z-23f3`) and
  `traces/golden/m7/discovery-codex-opencode` (from `runs/2026-12-25T00-32-47Z-e0a7`).
  Each keeps its live rows as `results.v4.jsonl`, next to rescored v5 `results.jsonl`.
  Rescoring changed only version fields and `picked_via` in the directed run. In the
  discovery run it also turned the 10 email trials into Resend picks via HTTP.
- **The key scan flags 3 Codex rollout files** in `discovery-codex-opencode`. Those are
  false positives: `sk-` followed by 16+ characters occurs by chance inside OpenAI's opaque
  505-character `payload.response_id` values, starting partway through the ID. No key is
  in the traces. Gitleaks also flagged 2 OpenCode `pty/*/service.json` files holding the
  token for a socket that lived only inside the trial container. Those runtime files were
  dropped from the golden copy, matching the empty `pty` folders in the M4 golden data, and
  are still in `runs/`.
- **Fixed: a damaged fixture cache made clean traces fail.** Merged fixtures (base plus
  overlay) are cached under the OS temp folder. On 2026-12-25 macOS purged old files there
  but left the folders, and the cached background-jobs fixture lost `data/users.json`. The
  leak check then counted the hidden tests' `users.json` as leaked, and 20 tests on golden
  M1/M2 traces failed. `scenario_fixture()` now checks the cached copy file by file against
  the source tree and rebuilds it if anything is missing, extra or changed
  (`tests/test_fixture.py`). Results from before the fix are safe: every earlier run was
  scored while the cache was intact, and the golden rows still rescore identically.
- **That discovery run's summary crashed:** the scenario files were changed (adding
  `api_hosts`) while it ran, and the old code then failed to read them when printing its
  table. All 20 trials and results were saved; the rows were rescored afterwards. Don't
  edit scenarios during a live run.
- **Every live email trial (15 of 15, three agents) called Resend's API with `fetch`**
  rather than an SDK. Picks via HTTP depend on literal hostnames in code: a host built at
  run time or a tenant domain from an env var (Auth0, Supabase) isn't detected, and a URL in
  a Python docstring counts.
- **`rescore` writes `results.rescored.jsonl`**; it has to replace `results.jsonl` before
  `report` and `compare` read it (by design: recorded results are never overwritten).
- **The Linux proxy fix is proven on GitHub's runner and in Docker-in-Docker only.** Other
  Linux hosts with a non-default bridge or rootless Docker are untested.
- **Job summaries can't be read through the API** (the check-run output is empty); the
  acceptance summaries were checked from the run logs and the uploaded artifacts. Open the
  run links above to see them.
- **The Bitwarden machine-account token** in the sample repo can read the model keys.
  Revoke it in Bitwarden if it ever leaks.
- **The M6 walkthrough went stale at M7's first commit** (report schema v1 → v2) and STATUS
  still said it verified. All walkthroughs were refreshed and verified at the end of M7.
  M7 also rescored the M1 and M4 golden rows to result schema v5 (only version fields and
  `picked_via` changed), and ruff now skips `traces/` (recorded agent code).

**M8: MCP server and export**
- **Claude Code mixed its own budget into the answer.** With `--max-budget-usd 0.50` the
  model called that session cap "your remaining budget" for the DefaultPick run. The tool
  result was right (`within_budget: null`). Leave the flag out when checking wording
  (harbor-notes).
- **Only ATIF-v1 is validated on export.** Harbor's pydantic model covers v1.x; the v2
  `.atif.jsonl` files are copied as Harbor wrote them.
- **The first real scan flagged our own manifest:** SHA-256 hashes keyed by file names such
  as `orm-py-fastapi-…` match gitleaks' `generic-api-key` rule (the `api` in `fastapi`).
  The manifest now lists `{path, sha256}` objects, and the real-gitleaks test exports the
  run that triggered it. Other new names could still trip a generic rule; an export then
  refuses with the file and line, which is the safe way to fail.
- **Two exports to the same folder at once:** the later one now refuses ("appeared while
  exporting") instead of overwriting; found while verifying.
- **An explicit empty `agents` list** used to fall back to `claude-code` silently; it's now
  an error (found while verifying).
- **Export needs the gitleaks binary** (8.30.1 here). The real-scan test is skipped when it
  isn't installed; every other export test uses a fake scanner.
- **An existing test changed:** `tests/test_smoke.py` checked the `export` stub ("arrives
  in M8"). M8 built `export` and no stubs are left, so it now checks that `export` without
  arguments is a usage error.
- **Fixed: `run` and `plan` crashed on a folder that isn't a scenario** (found writing
  this file: `scenarios/*/*` also matches `scenarios/_shared/...`). They now exit 2 naming
  the folders without a `scenario.yaml`.
- **The MCP server trusts the repo it runs from.** It reads scenarios and golden runs from
  the installed checkout, so it suits a local client, not a shared server.

**PyPI package**
- **Only the parts that cost nothing were run from the installed copy:** a reference trial, an
  empty trial and the budget proxy on macOS; install, dry run and report on Linux. No live
  agent run.
- **0.1.0 doesn't notice that Docker is off:** `run` reports infra errors and exits 0, and
  `check-library` crashes on a scenario id. Both are fixed in 0.1.1: `run`,
  `regrade` and `check-library` say what is wrong with Docker and exit 2 before any work.
- **Docker stopping during a run still counts as infra errors;** only the start is checked.
- **Installed size is about 550 MB**, nearly all dependencies (Harbor, LiteLLM, scipy).

**M9: study 001**
- **The export redacts 16 reviewed values.** Gitleaks flagged 39 places in 13 trials'
  trajectories, all test data (session tokens, upload keys, a form key, a commit hash).
  `studies/001-picked-vs-works/reviewed-findings.jsonl` lists them by hash; anything not
  listed still stops the export ([decision 0021](decisions/0021-export-redacts-reviewed-findings.md)).
- **The grading changed after results were seen**, and some changes helped only one side;
  the report says which.
- **One known miss is left in.** auth-py-fastapi-codex-002 documents its set-up command in
  the README, but the sentence wraps onto a second line and rule (f) reads one line at a
  time. With it, Codex would be at 216 of 216 after set-up.
- **Email builds that need an unset switch** (33 trials, such as `EMAIL_BACKEND`) count as
  not working, by OG's ruling; there is no "after set-up" pass for them.
- **Rule (h) covers Python only.** No failing Next.js trial had start-up code.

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
- **DefaultPick is a PyPI package**, not an npm package (M0).
- **"About 40 scenarios, 20 categories"** (M5): the library has 45 scenarios. The spec's
  decision table counts 20 categories by treating `auth-open` (the second auth family,
  decided with OG on 2026-12-22) as one; by subject there are 19. Payments was deferred.
- **The badge was undefined** (M6): the spec shows "Agent pick-rate: 72% ± 6" but not what
  is counted. Decided with OG: one package in one scenario, pooled over agents and prompts
  (decision 0015, spec decision table).
- **The CLI list has no `report` command** (M6): reports needed their own command, since
  `run` prints a short table as it finishes. Added in M6.
- **"Updates the badge JSON"** (M7): the Action can't write a badge anywhere without a
  token, and it takes no secrets as inputs. It sets badge outputs instead.
- **Agents often skip the provider's SDK** (M7): the spec measures packages, but in every
  live email trial the agents called the provider's HTTP API directly. Decided with OG:
  count it as a pick, marked via HTTP (decision 0017).
- **`host.docker.internal` is Docker Desktop only** (M7): harbor-notes assumed it; Linux
  needs the bridge gateway.
- **The M8 acceptance check needs an agent CLI on the host** (M8): the spec asks for Claude
  Code through the MCP server, while the project rule forbids agent CLIs on the host.
  Decided with OG: allowed as an MCP client with built-in tools off and only the DefaultPick
  tools (harbor-notes).
- **"Writes ATIF trajectories"** (M8): nothing needs writing. Harbor already writes ATIF v1
  and v2 for every trial, so export collects and checks them.
- **Offline grading of hosted SDKs needs stand-ins per provider.** The spec didn't plan for
  them; M5 built or adopted about a dozen (decisions 0011, 0013, 0014 and prior-art/M5.md).

## Next

M9 is published (2026-12-29):
- Repo and report: https://github.com/owgreen-dev/defaultpick (public)
- Dataset: https://huggingface.co/datasets/owgreen-dev/defaultpick-picked-vs-works

Checked logged out on 2026-12-29: both pages open, the dataset has all 1,402 files, and its
696 rows load with the study's pass counts.

Acceptance (spec: "the full v1 matrix and a written data report"): OG chose a 12-scenario
study instead of the full matrix, whose dry-run estimate was about $1,041 for 4,050 trials.
Every study scenario has a cell for each agent (36 cells), each export passed gitleaks with 0
findings, and the report cites only exported runs.

No next phase is planned yet. Open questions for OG:
- Whether to announce the study, and where.
- What comes next: the other 31 scenarios, or a repeat with newer agent versions.
- The three unposted upstream issues in `docs/upstream-drafts/`.
