# 0018: MCP server does dry runs only; export publishes ATIF and results after gitleaks

Date: 2026-12-25 · Milestone: M8 · Status: accepted

## Context
M8 (spec) gives agents a way into StackPicks, through an MCP server with `plan_run`,
`estimate_cost`, `run` and `get_report` and a `skills/stackpicks/SKILL.md`. It also adds
`stackpicks export`, which publishes a run as an open CC-BY dataset of ATIF trajectories
plus results JSONL after a gitleaks scan. The spec left three choices open, and OG settled
them on 2026-12-25:

1. Whether the MCP `run` tool may start live, paid runs.
2. What an export contains.
3. Where the acceptance check runs Claude Code as the MCP client.

## Decision
**MCP server (`stackpicks mcp`, stdio, official `mcp` SDK 2.4.1).**
- All four tools are read-only and spend nothing. `run` is always a dry run: it returns
  the plan, the estimate and the exact `live_command`, and the user runs that themselves
  with a `--budget-usd` cap. No API key ever reaches the server, so an AI client can't
  spend money through it.
- Client arguments are untrusted. A scenario must be `<category>/<stack>` (or
  `scenarios/<category>/<stack>`) and resolve to a folder with a `scenario.yaml` inside
  `scenarios/`. A run id must be a plain name in the runs folder, or
  `golden/<milestone>/<name>`. Trials per cell are capped at 10,000. Bad arguments come back
  as a `ToolError` with the reason (the SDK hides the text of any other exception).
- An omitted `agents` means `claude-code`; an explicit empty list is an error.

**Export (`stackpicks export <run> --out <dir>`).**
- Included: `results.jsonl` as the run has it; per trial, Harbor's ATIF files for the
  trial's final attempt (`trajectories/<trial_id>.json`, ATIF-v1.x, validated against
  `harbor.models.trajectories.Trajectory`; `trajectories/<trial_id>.atif.jsonl`, ATIF-v2,
  when present); `README.md` (a dataset card); `LICENSE.md` (a CC BY 4.0 notice linking the
  legal code); `manifest.json`.
- Left out: agent workspaces, native session files and raw CLI output, verifier output and
  hidden tests, Harbor `result.json`/`config.json`, and proxy logs. Trials without a
  trajectory (skipped, no trial folder, an agent that writes none such as the oracle, or an
  invalid ATIF file) are listed in the manifest with a reason.
- Order of checks: build in a staging folder next to `--out`; replace the repo path with
  `<repo>` and the home folder with `~`; stop if any scenario's hidden-test canary appears
  in any file; write the card and manifest in final form; then run
  `gitleaks dir <staging>` (with an empty ignore path, so a `.gitleaksignore` in the current
  folder can't hide findings). Any finding, a missing gitleaks, or a gitleaks error stops
  the export and deletes the staging folder. The published files are exactly the scanned
  ones.
- An existing `--out` needs `--force` and is replaced only after a clean scan. If `--out`
  appears while an export runs (two exports at once), the later one refuses rather than
  overwrite.
- The manifest is a new schema, `ExportManifest` v1 in `src/stackpicks/schemas`. File
  hashes are a list of `{path, sha256}` objects, not a path-to-hash map, because a hash
  keyed by a name such as `orm-py-fastapi-…` trips gitleaks' `generic-api-key` rule (found
  on the first real scan).
- The card names no repository URL, because the repo is private for now.

**Acceptance client.** Headless Claude Code on the host is the MCP client, with built-in
tools off (`--tools ""`), only the StackPicks server (`--strict-mcp-config`), and only its
four tools allowed. See `docs/harbor-notes.md` for why this doesn't break "never run an
agent CLI on the host".

## Consequences
- AI clients can plan, cost and read runs but can't run them. A future "live through MCP"
  option would need its own decision: a server-side cap, keys in the server's environment,
  and a confirmation step.
- The dataset holds what the agent said and did (the trajectory) and our labels (the
  results), not the final code. A reader can't rerun the hidden tests from an export.
- Export depends on the gitleaks binary. That's deliberate: no scan, no export.
