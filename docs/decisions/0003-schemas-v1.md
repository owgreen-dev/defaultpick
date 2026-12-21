# 0003: Schemas v1 (scenario, manifest, trial record, trial result)

Date: 2026-12-20 · Milestone: M1 · Status: accepted

SPEC gives example shapes and lets M1 refine them. This records where v1
(`src/stackpicks/schemas`) differs from the examples.

## Scenario (schema_version 1)
- Added `acceptance.entry_file`: the workspace file holding the entry point the hidden
  tests call. Used by the used-by check (decision 0002).
- Added `acceptance.canary`: a string that appears only in the hidden tests. Used by the
  leak check.
- `acceptance.services` are now started inside the verifier image (decision 0001), not by
  compose.
- `candidates[].packages` defaults to `[name]`. Mentions match name, aliases and package
  names.
- Unknown fields are rejected. `mode: directed` requires `target`.

## Run manifest (schema_version 1)
- `images` records `inputs-sha256:<hex>`, a hash of the stack Dockerfile plus the fixture
  files, rather than a registry digest. Harbor builds the image locally per task, so there
  is no pushed digest to cite.
- `budget_usd` and `litellm_key_alias` are null for $0 runs (the oracle and nop agents).
- `agents[].harbor_agent` must name Harbor's agent. OpenCode is `opencode-v2`
  (see prior-art/M0).

## Trial record (new; runs/<run_id>/trials/<trial_id>.json)
- Not in SPEC. It holds what the runner knew about a trial that Harbor didn't record: the
  plan cell, Harbor's trial dir, LiteLLM spend delta, attempts and status. `rescore` reads it.

## Trial result (schema_version 1)
- Added `schema_version`.
- Added `leak`. When true, `tests_passed` is forced to false.
- `outcome` adds `skipped` for trials the budget governor never started. Like
  `infra_error`, it is excluded from rates.
- `exit_reason` is `completed`, `timeout`, or Harbor's exception type name.
- `usd` is the LiteLLM key spend delta. In M1 trials run one at a time, so the delta
  belongs to that trial.
