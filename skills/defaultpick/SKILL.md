---
name: defaultpick
description: Plan, cost and read DefaultPick runs, which measure whether coding agents (Claude Code, Codex CLI, OpenCode) mention, pick, install and correctly use libraries. Use when someone asks which library agents choose for a task, how often an agent uses their package correctly, what a benchmark run would cost, how two runs or agent versions compare, or to publish a run as an open dataset.
license: Apache-2.0
compatibility: Needs the DefaultPick repo with uv. Live runs also need Docker, Harbor and a LiteLLM proxy with vendor keys in the environment; planning, estimating and reports need neither.
metadata:
  project: defaultpick
  spec: docs/SPEC.md
---

# DefaultPick

DefaultPick runs coding agents on small app tasks inside containers and records what they
did: which libraries they mentioned, picked and installed, and whether hidden tests pass
with the code they wrote. Results are rates with 95% intervals per scenario and agent.

A scenario id is `<category>/<stack>`, for example `email/ts-next`,
`background-jobs/ts-next` or `orm/py-fastapi`. The scenarios live in `scenarios/`.

## Two ways in

- **MCP server** (for AI clients): `uv run defaultpick mcp` serves five tools over stdio.
  They only plan, estimate and report. They never start agents or spend money.
  - `plan_run`: the trials a run would contain, plus a worst-case cost bound.
  - `estimate_cost`: expected cost from recorded spend of earlier runs, per cell and in
    total, and whether it fits a budget.
  - `run`: a dry run. It returns the plan, the estimate and the exact `live_command` for
    the user to run themselves.
  - `get_report`: the report of a finished run (`golden/<milestone>/<name>` for recorded
    runs), as markdown or JSON.
  - `study_results`: what agents picked in the published study and whether it worked, by
    area (`email`, `auth`, `file-storage`, `feature-flags`, `llm-sdk`), task or agent. Start
    here for "which library do agents choose for X?". Pass on the notes it returns.
- **CLI** (for people and shell-capable agents): the commands below.

## Rules

1. **Estimate before running.** Always start with `estimate_cost`, or with
   `uv run defaultpick run <scenario> --dry-run`. Show the user the total.
2. **Never start a live run yourself.** Live runs call paid models. Give the user the
   command, and let them choose the cap: `--budget-usd` is required and is a hard limit
   enforced by the proxy. API keys come only from the user's environment, never from
   files, prompts or tool arguments.
3. **Report intervals, not just rates.** A cell reads like `70% [35-91]`. A `*` means
   fewer than 5 prompt phrasings back the interval, so treat it as rough. Never pool
   results across stacks or scenarios that the report keeps apart.
4. **Directed and discovery runs answer different questions.** Discovery (the default)
   asks which library the agent picks on its own. Directed (`--package <name>`) names the
   library in every prompt and measures correct use.

## Commands

```bash
# What would it cost? (no agents run, nothing spent)
uv run defaultpick run scenarios/email/ts-next --agents claude-code,codex --trials 10 --dry-run

# The trials a run would contain
uv run defaultpick plan scenarios/email/ts-next --agents claude-code --trials 10

# A live run, typed by the user with their own cap and keys
uv run defaultpick run scenarios/email/ts-next --agents claude-code --trials 10 --budget-usd 5

# Read a finished run (runs/<run_id>, or a recorded run folder)
uv run defaultpick report <run_id> --format markdown
uv run defaultpick report <run_id> --format badge --scenario email/ts-next --package resend

# Did a new agent version get worse? (Newcombe interval, Benjamini-Hochberg)
uv run defaultpick compare <before_run_id> <after_run_id> --format markdown

# Recompute results from saved trajectories, no agents
uv run defaultpick rescore <run_id>

# Publish a run as a CC BY 4.0 dataset (ATIF trajectories plus results); refuses on any
# gitleaks finding or hidden-test leak
uv run defaultpick export <run_id> --out exports/<run_id>
```

## Reading a report

- **Picked**: the package the final code uses for the task, or the provider's API called
  directly over HTTP (marked "via HTTP").
- **Installed**: added to the manifest, whether or not it's used.
- **Tests passed**: the hidden acceptance tests passed. They enter the container only after
  the agent exits.
- **Correct use**: picked, tests passed, and the tested entry point reaches code that uses
  the package.

More detail: `docs/SPEC.md` (method), `docs/decisions/` (why each choice was made) and
`docs/STATUS.md` (what works now).
