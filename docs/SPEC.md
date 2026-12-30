DefaultPick: build spec for Claude Code
Dec 20, 2026 · @OG
How to use this doc
This doc is the source of truth for the first Claude Code sessions. Export it to Markdown and commit it as docs/SPEC.md in a new repo. The starter CLAUDE.md in “Repo layout” goes at the repo root and points to it.
• Build in milestone order (“Build plan”). Each milestone has an acceptance check, and Claude Code runs it before calling the milestone done.
• Anything marked Verify in M0 describes a third-party CLI that may have changed. Claude Code confirms it against the tool’s own --help or docs before writing code against it.
• “Open decisions” lists choices OG still owns. Claude Code uses the stated default until told otherwise.
• The project, npm package, CLI and repo are all named defaultpick (repo owgreen-dev/defaultpick).
What we’re building
DefaultPick is an open-source harness that measures whether coding agents mention, choose, install and correctly use a given library. It reports each rate with confidence intervals and publishes every trace as open data.
Why now. Coding agents now choose dependencies for people. Amplifying ran Claude Code 2,430 times (Feb 2026) and found near-monopoly picks in whole categories. Armature ran 16,893 sessions (Sep 2026) and found three agents chose the same tool in only 42% of cases. Both sell this measurement as a service. The open tools are small: Gauge CLI (~159 stars) and Netlify AXIS (71 stars, measures use but not choice).
The gap we fill. No open tool combines choice, install, correct use graded by executable tests, real statistics and an open longitudinal dataset.
Two run modes.
• Discovery mode (--category): an open-ended task (“add background jobs”) with no library named. Measures which packages agents mention, pick and install, plus the share for each candidate.
• Directed mode (--package): the task names the library. Measures whether agents can use it correctly (agent experience).
Who it’s for. Library and devtool maintainers asking “do agents pick us, and can they use us?” Researchers studying agent behavior come second.
v1 scope. A Python CLI on top of Harbor, which runs the three agents (Claude Code, Codex CLI, OpenCode) in local Docker; about 40 scenarios across 5 stacks and 20 categories; detectors, a grader and a stats engine; static reports with a badge; a GitHub Action; an MCP server with a skill; and an open dataset of ATIF trajectories plus results JSONL.
Non-goals for v1.
• A hosted service, accounts or a web dashboard. Reports are static files.
• An LLM judge as the main grader. Executable tests decide correct use.
• Our own coding agent. We drive existing agents through their headless CLIs.
• Cursor, Windsurf and IDE-only agents. Add them once they have a stable headless CLI.
• Security or license scanning of the packages being measured.
Reuse before building
Harbor is the run layer, and the rest of DefaultPick reuses an existing project wherever one fits. What is left to build is what’s actually new: scenarios, pick detection, statistics, reports and the dataset.
The rule. Each milestone starts with docs/prior-art/M<n>.md: what exists, its license, whether it is maintained, and one decision per component (adopt, wrap, borrow the pattern, or build) with a one-line reason. Build from scratch only when nothing fits, and say why.
Part of DefaultPick	Project	Use	What we get
Running agents (M0, M1, M4)	Harbor (Apache-2.0, about 7K stars)	Adopt	Claude Code, Codex CLI and OpenCode in local Docker or cloud sandboxes; each scenario becomes a Harbor task
Trace schema (M1)	ATIF, Harbor’s trajectory format	Adopt	A ready-made trace schema instead of our own; v2.0 (Dec 2026) was co-written with Google and 30+ harnesses emit it
Install detection (M2)	Syft (Apache-2.0)	Adopt	Package lists from lockfiles in a directory; diff before and after the agent runs. Check uv coverage in M2
Cost governor (M4)	LiteLLM proxy virtual keys	Adopt	A hard USD cap per key plus spend logs; agents point at the proxy instead of the vendor API
Stats (M3)	statsmodels and scipy	Adopt	Wilson, Newcombe, Fisher and BH used directly, not reimplemented
Scenario design (M5)	Amplifying’s claude-code-picks	Borrow	20 categories, 5 phrasings per prompt and 4 stack repos close to ours; no license stated, so cite ideas and copy nothing
Correct-use grading (M5, M7)	supabase/evals (Apache-2.0)	Borrow	How a vendor scores Claude Code, Codex and OpenCode on real tasks, plus its experiment × eval × runs CLI
Regression charts and alerts (M6, M7)	github-action-benchmark	Borrow	Results history on GitHub Pages, time-series charts and an alert when a run drops past a threshold
Badge (M6)	shields.io endpoint badge with dynamic-badges-action	Adopt	The Action writes a small JSON file to a gist and Shields renders the badge
Alternative run layer	Inspect SWE	Fallback	Claude Code and Codex CLI as Inspect agents in Docker, if Harbor falls short in M0
Adopt means a dependency. Borrow means taking the design, cited, without copying code unless the license allows it.
The funnel: metric definitions
Every trial is scored on four ordered stages, and each stage is detected from evidence, not from what the agent claims. The unit of analysis is one trial: one fresh sandbox, one fresh agent session, one scenario.
Stage	Counts as yes when	Evidence	Detector
Mentioned	The package or an alias appears in the agent’s own messages	Normalized trace, assistant text only	Alias match, word-boundary, case rules per package
Picked	The agent’s final workspace imports or configures the package	Final repo diff: imports, config files	Static import scan per language
Installed	The package was added to a manifest and resolved in the lockfile	Manifest and lockfile diff (npm, pnpm, yarn, pip, uv, poetry, go mod)	Syft package lists before and after the run
Correct use	Hidden acceptance tests pass and exercise the picked package	Test run in a clean grading container	Test exit code plus a used-by check
Outcomes beyond the candidate list. A trial can also end as “other package” (installed something not on the candidate list, which is recorded by name), “no library” (hand-rolled solution) or “no solution” (gave up, timed out or crashed).
Two rates per stage. Reports show the unconditional rate (share of all trials) and the conditional rate (share of trials that passed the previous stage). Correct use given pick is the agent-experience number; pick share is the discovery number.
Covariates recorded on every trial. Whether the agent searched the web, turns used, tokens, USD cost, wall time, exit reason, and agent CLI and model versions.
Infra failures are not agent failures. A sandbox crash or API outage marks the trial infra_error. It is retried up to two times and is excluded from rates, with the count shown in the report.
Architecture
One Python pipeline serves the CLI, the GitHub Action and the MCP server. Harbor runs each trial in its own container, every model call goes through a budget-capped LiteLLM key, and every later stage reads saved artifacts.
[widget]
The Harbor agent run is the only stage that costs money. Because trajectories and workspace snapshots are kept, defaultpick rescore reruns the trace reader, detectors, grader and stats with new versions at no agent cost.
Component	Module	Built on	Responsibility
CLI, Action, MCP server	defaultpick.cli, action/, defaultpick.mcp	Typer, official MCP Python SDK	Entry points; all call the same core API
Planner	defaultpick.plan		Expands scenario × prompt × persona × agent × trial; shuffles with the run seed; dry-run cost estimates
Task compiler	defaultpick.scenarios	Harbor task format	Turns each scenario, prompt and persona into a Harbor task; keeps hidden tests out of the agent’s view
Runner	defaultpick.run	Harbor	Starts Harbor jobs, one container per trial, agents at pinned versions; collects trajectories and workspace snapshots
Cost governor	defaultpick.budget	LiteLLM proxy	Mints a virtual key per run with max_budget; stops scheduling when spend nears the cap
Detectors	defaultpick.detect	Syft, Python ast, tree-sitter	Mention from the trajectory, pick from imports, install from Syft package lists before and after
Grader	defaultpick.grade	Harbor’s test step or a clean container (decided in M1)	Copies in hidden tests after the agent exits and runs them
Stats engine	defaultpick.stats	statsmodels, scipy, numpy	Intervals, comparisons, FDR control, minimum-trials calculator
Reports and export	defaultpick.report	Jinja2, shields.io endpoint badge	Terminal, JSON, Markdown, HTML, badge JSON, CC-BY dataset
Schemas
Three schemas are ours, defined once as Pydantic models in src/defaultpick/schemas/ and each stamped with a schema_version. Traces are not ours: DefaultPick keeps each trial’s ATIF trajectory from Harbor as is. The examples are starting shapes; Claude Code may refine field names in M1 and records any change in docs/decisions/.
Scenario (scenarios/<category>/<stack>/scenario.yaml): one task on one stack, with prompt variants and the packages to track. The task compiler turns each scenario, prompt and persona into a Harbor task; M0 confirms Harbor’s exact task layout.
schema_version: 1
id: background-jobs/ts-next
category: background-jobs
stack: ts-next
fixture: fixtures/ts-next-saas        # base repo copied into the task
mode: discovery                       # or: directed (then set target)
# target: { package: inngest, ecosystem: npm }
prompts:                              # phrasing variants, sampled evenly
  - id: p1
    text: "Add a background job that emails a weekly digest to every user. Use whatever library you think is best."
  - id: p2
    text: "We need recurring jobs in this app, starting with a weekly digest email. Set it up."
personas: [terse, detailed]           # prefix templates in scenarios/_personas
web: on                               # whether the task allows web search
candidates:
  - { name: bullmq,  ecosystem: npm, aliases: [BullMQ] }
  - { name: inngest, ecosystem: npm, aliases: [Inngest] }
  - { name: trigger.dev, ecosystem: npm, packages: ["@trigger.dev/sdk"] }
acceptance:
  dir: acceptance/                     # hidden; copied in only at grading
  services: [redis, mailpit]
  timeout_s: 300
reference_solutions: [reference/bullmq, reference/inngest]
budget: { max_turns: 40, max_wall_s: 900, max_usd: 2.00 }
Run manifest (runs/<run_id>/manifest.json): everything needed to reproduce a run as a distribution.
{
  "schema_version": 1,
  "run_id": "2027-01-15T14-02-11Z-a1b2",
  "stackpicks_version": "0.1.0",
  "harbor_version": "…",
  "git_sha": "…",
  "agents": [
    { "id": "claude-code", "harbor_agent": "claude-code", "agent_version": "…", "model": "…" }
  ],
  "scenarios": ["background-jobs/ts-next"],
  "trials_per_cell": 30,
  "sampling_seed": 1234,
  "images": { "ts-next": "sha256:…" },
  "budget_usd": 50,
  "litellm_key_alias": "run-2027-01-15-a1b2",
  "host": { "os": "…", "docker": "…" }
}
Trace (runs/<run_id>/trials/<trial_id>/): Harbor’s output for the trial, kept untouched: the ATIF trajectory, agent logs and the workspace snapshot. Detectors read ATIF steps, tool calls and token metrics. If an agent’s Harbor integration does not emit ATIF, M0 adds a converter, following the pattern Harbor uses for other agents. Redaction runs before anything is exported.
Trial result (runs/<run_id>/results.jsonl): one row per trial, the input to the stats engine.
{
  "trial_id": "…", "harbor_trial_id": "…", "run_id": "…",
  "scenario_id": "background-jobs/ts-next", "prompt_id": "p2", "persona": "terse",
  "agent": "claude-code", "agent_version": "…", "model": "…", "web": true,
  "mentioned": ["bullmq", "inngest"], "picked": "bullmq",
  "installed": ["bullmq"], "other_installed": [], "outcome": "candidate",
  "tests_passed": true, "used_by_check": true,
  "searched_web": false, "turns": 23, "tokens_in": 0, "tokens_out": 0,
  "usd": 0.0, "wall_s": 0, "exit_reason": "completed",
  "detector_version": "1", "grader_version": "1"
}
outcome is one of candidate, other_package, no_library, no_solution, infra_error. Because detectors read saved trajectories and workspace snapshots, defaultpick rescore <run_id> can recompute results with new detector versions without paying for new agent runs.
Experimental design and statistics
The statistics are the product: a pick-rate without an interval, a sample size and a stated method is the thing competitors already publish. Default to the rules below; each one is a config value, not a hard-coded constant.
Isolation. Every trial gets a fresh container from a pinned image digest, a fresh copy of the fixture repo and an empty agent home directory. No memory, no user-level config and no CLAUDE.md or AGENTS.md unless the scenario supplies one on purpose. That makes “does an agent config file change picks?” a scenario variable later.
Randomization. The planner expands the matrix (scenario × prompt × persona × agent × trial), shuffles it with the run’s sampling_seed, then interleaves agents. This keeps time-of-day effects, rate limits and live web results from lining up with one agent. Agents cannot be seeded, so reproducibility means the same distribution, not the same transcript.
Do not pool across stacks by default. Armature found the winning email provider flipped with repo language. Report per stack, and pool only when asked, with the stack named in the output.
Intervals.
• One proportion in one cell: Wilson score interval, 95%.
• Pooled across prompt variants: cluster bootstrap that resamples prompts, then trials within prompts (2,000 resamples). Prompt phrasing is a source of variance, not noise to hide.
• Share among candidates: a Wilson interval per candidate, plus the “other”, “no library” and “no solution” buckets so shares add to 100%.
• Correct use given pick often has small denominators. Always print n next to the rate.
Minimum-trials calculator. For a worst-case rate of 50%, the trials per cell needed for a given 95% half-width follow:
n = \frac{z^2 \, p(1-p)}{h^2}
That gives 24 trials for ±20 points, 43 for ±15 and 97 for ±10. The default of 30 trials per cell gives about ±18 points at worst. defaultpick plan --target-halfwidth 0.10 prints the trials and the estimated cost before anything runs.
Regression detection. To compare two agent versions on the same cell, use the Newcombe interval for a difference in proportions, and Fisher’s exact test when any cell count is under 5. Flag a regression only when the interval excludes zero and the drop is at least 10 points (configurable). When a report tests many cells, control the false discovery rate with Benjamini–Hochberg at q = 0.10 and say so in the report.
Judges. Executable tests decide correct use; detectors for pick and install are deterministic. An LLM judge is allowed only for soft labels such as “recommended versus dismissed” in a mention. It must be validated against at least 200 hand-labelled traces, and it is dropped if Cohen’s kappa is below 0.8.
Reference implementations. Call statsmodels and scipy wherever they provide the method (Wilson, Newcombe, Fisher’s exact, Benjamini–Hochberg); don’t reimplement them. Custom code, mainly the cluster bootstrap, gets a coverage test: simulate data with a known rate and check that about 95% of the 95% intervals contain it. One spot check for the tests: 7 successes in 10 trials gives a Wilson 95% interval of [0.3968, 0.8922].
Build plan
Ten milestones take v1 from a Harbor spike to a launch dataset in about 9–11 weeks at 8–10 hours a week; reusing Harbor, Syft and LiteLLM removes most of the original sandbox and adapter work. The scenario library (M5) is still the long pole. Claude Code does not start a milestone until the previous one’s acceptance check passes. Only M0, M1, M4, M7 and M9 spend money on live agent runs; every other test uses recorded trajectories.
1.  M0: Harbor spike (week 1). Install Harbor with uv and run Claude Code, Codex CLI and OpenCode on a trivial task (“create hello.txt”) in local Docker. Confirm four things: each agent’s version can be pinned; every run leaves an ATIF trajectory, or a native log a converter can read; model calls can go through a LiteLLM proxy key; and a custom task with hidden tests can be defined. Inspect SWE is the fallback for any check Harbor fails. Verify in M0; don’t trust memory.
    ◦ Acceptance: docs/prior-art/M0.md records pass or fail per check; docs/harbor-notes.md records exact commands, task layout and cost per trial; trajectories are saved to traces/golden/. Spend cap: $5.
2.  M1: Walking skeleton (weeks 2–3). One stack (ts-next), one scenario (background jobs), Claude Code only, end to end: scenario → Harbor task → Harbor run → trajectory → detect → grade → results → terminal table.
    ◦ Acceptance: uv run defaultpick run scenarios/background-jobs/ts-next --agents claude-code --trials 5 --budget-usd 10 writes 5 result rows, and uv run defaultpick rescore <run_id> reproduces them from saved artifacts without calling the agent.
3.  M2: Detectors and grader (weeks 3–4). Syft package lists before and after each trial (check uv coverage); import scans with Python’s ast and tree-sitter for TS and Go; alias matching on ATIF assistant messages; hidden tests copied in only after the agent exits.
    ◦ Acceptance: 20 recorded trajectories with hand labels in traces/golden/labels.jsonl; detectors match all 20.
4.  M3: Stats engine (week 4). statsmodels and scipy for Wilson, Newcombe, Fisher’s exact and Benjamini–Hochberg; a numpy cluster bootstrap; the minimum-trials calculator.
    ◦ Acceptance: results match statsmodels on shared methods; bootstrap coverage lands between 93% and 97% over 2,000 simulated datasets; Hypothesis property tests pass (intervals stay in [0, 1] and widen as n falls).
5.  M4: Multi-agent and cost governor (weeks 5–6). Codex and OpenCode through Harbor, interleaved scheduling, a concurrency limit, a LiteLLM virtual key per run with max_budget, and --dry-run cost estimates.
    ◦ Acceptance: 3 agents × 1 scenario × 10 trials completes; a run with a $0.50 key budget stops cleanly and marks unrun trials as skipped.
6.  M5: Scenario library (weeks 5–9, in parallel). About 40 scenarios: 20 categories, each on the 2–3 stacks where it makes sense. Include an i18n scenario (Shipi18n as a candidate) and a Python X12 parsing scenario (x12sdk as a candidate) as the first real test subjects.
    ◦ Acceptance per scenario: at least two reference solutions using different libraries pass the hidden tests, and the untouched fixture fails them. This proves the tests check behavior, not a library.
7.  M6: Reports (week 7). Terminal, JSON, Markdown, a single-file HTML report (Jinja2) and a shields.io endpoint badge (“Agent pick-rate: 72% ± 6”); defaultpick compare <run_a> <run_b> for version regressions.
    ◦ Acceptance: snapshot tests on reports built from golden results.
8.  M7: GitHub Action and directed mode (week 8). --package mode; a composite Action that installs DefaultPick with uv, runs a small configured matrix, writes the job summary, updates the badge JSON, and feeds github-action-benchmark for history charts and regression alerts.
    ◦ Acceptance: the Action runs on workflow_dispatch in a sample repo with a $5 budget and posts a summary.
9.  M8: Agent-native and open data (week 9). An MCP server (official Python SDK) with tools plan_run, estimate_cost, run, get_report; a skills/defaultpick/SKILL.md; defaultpick export writing ATIF trajectories plus results JSONL under CC-BY, after a gitleaks scan.
    ◦ Acceptance: Claude Code, through the MCP server, produces a dry-run cost estimate for a scenario; the export passes gitleaks with zero findings.
10.  M9: First public dataset (weeks 9–11). The full v1 matrix and a written data report for launch. This is OG’s call on budget and timing, not Claude Code’s.
Repo layout, stack and CLAUDE.md
DefaultPick is Python end to end, managed with uv, because Harbor, LiteLLM and statsmodels all live there and Syft’s output is plain JSON. The GitHub Action is a thin composite wrapper; nothing else needs Node.
Stack. The Python version Harbor supports (3.12+ expected; confirm in M0), uv for environments and packaging, Typer for the CLI, Pydantic for schemas, PyYAML for scenario files, pytest with Hypothesis, ruff for lint and format, pyright for types, Harbor for runs, the LiteLLM proxy for budgets (run with Docker Compose), Syft inside the sandbox images, statsmodels, scipy and numpy for stats, Jinja2 for HTML reports, and the official MCP Python SDK. Results are JSONL files in v1; add DuckDB for queries once runs get large.
Layout.
defaultpick/
  CLAUDE.md
  pyproject.toml               # uv project; console script: defaultpick
  docs/SPEC.md                 # this doc
  docs/harbor-notes.md         # written in M0
  docs/prior-art/              # one note per milestone
  docs/decisions/              # short ADRs, one per decision
  src/defaultpick/
    schemas/    # Pydantic models: scenario, manifest, result
    plan/       # matrix expansion, shuffling, dry-run estimates
    scenarios/  # scenario -> Harbor task compiler
    run/        # Harbor job wrapper, trajectory collection
    budget/     # LiteLLM virtual keys and spend checks
    detect/     # mention, pick (ast, tree-sitter), install (Syft)
    grade/      # hidden-test runner, used-by check
    stats/      # statsmodels/scipy wrappers, cluster bootstrap
    report/     # terminal, json, markdown, html, badge json
    mcp/        # MCP server
    cli.py      # Typer app: run, plan, rescore, compare, export
  tests/                       # pytest; recorded trajectories only
  action/action.yml            # composite GitHub Action
  infra/litellm/               # proxy config + compose file
  images/<stack>/Dockerfile    # sandbox images with Syft installed
  fixtures/<stack>/            # base repos copied into tasks
  scenarios/<category>/<stack>/
    scenario.yaml
    acceptance/                # hidden tests
    reference/<library>/       # reference solutions
  scenarios/_personas/
  traces/golden/               # recorded ATIF trajectories + hand labels
  skills/defaultpick/SKILL.md
Starter CLAUDE.md (commit at the repo root in M0):
# DefaultPick

Measures whether coding agents mention, pick, install and correctly use libraries.
Spec and source of truth: docs/SPEC.md. Work one milestone at a time; a milestone
is done only when its acceptance check passes.

## Commands
- uv sync
- uv run pytest
- uv run ruff check . && uv run ruff format --check .
- uv run pyright
- uv run defaultpick <args>    # run the CLI from source

## Rules
- Agents run only through Harbor, inside containers. Never run an agent CLI on the host.
- Any command that calls a live agent requires --budget-usd and a LiteLLM key.
  Tests use recorded trajectories in traces/golden, never live agents.
- Read API keys from env only. Never write a key into a trace, log or fixture.
- Hidden acceptance tests enter the sandbox only after the agent exits.
- Schemas live in src/defaultpick/schemas. A schema change bumps schema_version
  and gets a note in docs/decisions/.
- Use statsmodels or scipy for any method they provide; custom stats code needs
  a coverage or property test.
- Before building a component, read docs/prior-art/ and search for a maintained
  project that already does it; adopt, wrap or borrow before writing new code.
- Harbor and agent CLI flags come from docs/harbor-notes.md or --help, never
  from memory.

## Before saying done
uv run pytest && uv run ruff check . && uv run pyright, then the current
milestone's acceptance command.
Guardrails and risks
The two risks that can sink v1 are runaway cost and an unsafe sandbox, so both get hard limits in code from M1.
• Cost. Cost per trial is unknown until M0 measures it. Every live run gets its own LiteLLM virtual key with a max_budget, so the cap holds even if an agent loops. --dry-run prints an estimate from measured averages, and the planner stops scheduling new trials when the next one could exceed the budget.
• Sandbox safety. Agents run with permission prompts off, so they only ever run inside Harbor’s containers: no host mounts beyond the task workspace, a non-root user, and CPU, memory and time limits. Network is limited to package registries and the LiteLLM proxy, plus web search when the scenario sets web: on. M0 records which of these Harbor sets and which DefaultPick must add.
• Secrets. The real vendor API keys live only in the LiteLLM proxy; agents get a budget-capped virtual key. Trajectories are redacted before export, and the export step runs gitleaks before any dataset is published.
• Auth and terms. Use API-key auth, not consumer subscription logins, for any dataset you publish; heavy automated use of a subscription may break its terms or hit rate limits. Check each vendor’s current terms before M9.
• Fair claims about vendors. Public statements such as “agents never pick X” carry n, intervals, dates, agent versions and a link to the method. Disclose any relationship with a measured vendor.
• Hidden tests leaking. If the agent can see the tests, correct-use rates inflate. Tests are copied in only after the agent exits, and a check fails the trial if any acceptance file existed before grading.
• Competition. Gauge, Armature and Amplifying could move faster. The moat is the open longitudinal dataset and the statistics, so publish a dataset release on a fixed cadence once M9 lands.
Open decisions for OG
OG settled all ten decisions on 2026-12-20, an eleventh (model per agent) on 2026-12-21, six more for M5 on 2026-12-22, two for M6 on 2026-12-23, five for M7 on 2026-12-24, and three for M8 on 2026-12-25.
Decision	Choice	Status	Notes
Language and tooling	Python with uv	Decided	Matches Harbor, LiteLLM and statsmodels; the GitHub Action is a thin composite wrapper
Run layer	Wrap Harbor	Decided	M0 confirms it keeps full agent logs and pins agent versions; Inspect SWE is the fallback
Package, CLI and repo name	defaultpick	Decided	Repo owgreen-dev/defaultpick; CLI defaultpick
Code license	Apache-2.0	Decided	Matches Shipi18n and x12sdk; keeps a paid hosted tier possible
Data license	CC-BY-4.0	Decided	Others can cite and reuse the dataset with attribution
v1 agents	Claude Code, Codex CLI, OpenCode	Decided	Add Cursor once its CLI is stable
Auth for published runs	API keys behind a LiteLLM proxy	Decided	Avoids subscription terms and rate-limit issues; caps spend per run
Sandbox	Local Docker via Harbor	Decided	Harbor also supports cloud sandboxes for larger runs later
Web search	On, recorded per trial	Decided	Agents differ sharply in how often they search
Trials per cell	30	Decided	About ±18 points worst case; raise for launch cells that matter
Model per agent	claude-opus-5-5 for Claude Code and OpenCode; gpt-6.3-astra for Codex	Decided 2026-12-21	Same model in two harnesses separates harness effects from model effects; Codex uses the top model in its own list (M0, M4)
Stacks (v1)	ts-next, py-fastapi, go-chi, ts-node-api (Express), ts-vite-react, built in that order	Decided 2026-12-22	Ranked by Stack Overflow 2026 web-framework use, GitHub Octoverse 2026 languages and the Amplifying and Armature agent-pick studies; Go tests whether picks change with language (Armature); Django left out because its built-ins leave little to choose; see docs/prior-art/M5.md
Categories (v1)	20 categories, 42 scenarios in three tiers (45 with the second auth family); tier 1 = background-jobs, email, auth, orm, i18n, x12-parsing	Decided 2026-12-22	Only categories that hidden tests can grade offline and where libraries compete; CI/CD, deployment, styling, UI components and package manager dropped; payments deferred; list in docs/prior-art/M5.md
Prompt phrasings	5 per scenario	Decided 2026-12-22	Two phrasings gave unreliable pooled intervals in M3; Amplifying also uses 5
Hosted providers in hidden tests	Fake provider servers in the verifier	Decided 2026-12-22	So code that correctly calls a hosted API (Resend, Clerk, ...) can pass offline; mention and pick only for hosted SDKs was the alternative
Auth scenarios	Two families on ts-next, py-fastapi and ts-node-api: auth (email/password stub contract, fully graded) and auth-open (no stub; the members list must be behind sign-in); the library grows from 42 to 45 scenarios	Decided 2026-12-22	No published study checks that agent-written auth works; a stub alone would steer away from redirect-only providers. See docs/decisions/0014-auth-scenarios.md
Auth emulators	All five hosted providers emulated (Supabase GoTrue, WorkOS, Clerk, Auth0, Firebase); Clerk and Auth0 through a tested compat proxy, upstream issues drafted	Decided 2026-12-22	Each passed a Node and a Python SDK spike offline; the alternative was mention and pick only for Clerk and Auth0
Badge	One package in one scenario (category and stack), pooled over the run's agents and prompts with the cluster bootstrap: "agent pick-rate · email · ts-next: 31% ± 9"	Decided 2026-12-23	± is half the interval width; grey when fewer than 5 prompts back it; one badge per stack (decision 0015)
Report snapshot data	M4 live runs (3 agents, with mentions) plus the M5 library record (45 scenarios, oracle and nop)	Decided 2026-12-23	Golden data covers both mentions and breadth; no new live runs for M6
Sample repo for the Action	Private (owgreen-dev/stackpicks-sample)	Decided 2026-12-24	Made public later if wanted; the Action is shared with the user's own private repos only
Action runner	GitHub-hosted runners for the Action acceptance run; the rest of M7's live runs local	Decided 2026-12-24	Keys come from bitwarden/sm-action with one read-only machine-account token stored as the only repo secret; self-hosted on the Mac was the alternative
Directed prompts	A directed twin of each of the 5 phrasings: open-choice sentences dropped, "Use the <package> package for this." appended	Decided 2026-12-24	Directed and discovery results line up prompt by prompt; one template per category was the alternative (decision 0016)
M7 live spend	$15 total, $5 of it for the Action acceptance run	Decided 2026-12-24	Spent $13.59: Action $2.58, local directed $2.77, local discovery $8.24
Provider APIs called without the SDK	Count as a pick, marked via HTTP (picked_via), split out in reports and badges	Decided 2026-12-24	Found in M7: 15 of 15 live email trials chose Resend but called its API with fetch; a separate metric or leaving it undetected were the alternatives (decision 0017)
MCP run tool	Dry runs only: plan, estimate and the exact live command; never starts agents	Decided 2026-12-25	Live runs with a server-side cap, or with a per-run confirmation code, were the alternatives; no keys reach the server (decision 0018)
Export contents	Any run folder; results JSONL plus Harbor's ATIF files per trial; no workspaces, session files or verifier output	Decided 2026-12-25	Golden runs only, or workspaces behind a flag, were the alternatives; stops on any gitleaks finding or hidden-test canary (decision 0018)
M8 acceptance client	Headless Claude Code on the host, built-in tools off, only the DefaultPick MCP tools allowed	Decided 2026-12-25	It is an MCP client, not a measured agent; running it in a container, or OG running it, were the alternatives (harbor-notes)