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
milestone's acceptance command. At the end of a milestone, write
docs/walkthroughs/<milestone>.md with `uvx showboat@0.6.1` (recorded data only,
no live agent runs) and check that `uvx showboat@0.6.1 verify` exits 0. Then update
docs/STATUS.md in place.
