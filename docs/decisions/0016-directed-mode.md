# 0016: Directed mode, `target` in the schemas, prompts that cycle first

Date: 2026-12-24 (M7). Status: accepted.

## Context

The spec's directed mode ("the task names the library; measures whether agents can use it
correctly") has a scenario-level form (`mode: directed` plus `target`), so each package
would need its own copy of a scenario: 427 copies for the current library. Decided with OG
on 2026-12-24: directed prompts are a directed twin of each scenario's 5 phrasings, chosen
at run time with `stackpicks run --package`.

## Decision

**Directed twins** (`stackpicks.scenarios.directed`):
- `directed_prompt(text, candidate)` drops the sentence that hands the choice to the agent
  ("Use whatever library you think is best.", "Pick the approach you'd use in
  production."), removes the clause form (", using the auth approach you'd use in
  production"), and appends "Use the `<package>` package for this." The package is the
  candidate's first entry in `packages` (its name when none are listed).
- A test checks every twin in the library (45 scenarios × 5 prompts × every candidate):
  it ends with the sentence that names the package, says so once, and no open-choice
  phrase is left. No phrasing needed hand-written text, so the scenario schema is
  unchanged. Other "whatever" phrases ("Add whatever the app needs to send it.") stay,
  since they don't conflict with naming a package.
- `--package` accepts a candidate's name or any of its packages, and must name a
  candidate of every scenario in the run. The run stores the candidate's name.
- The oracle uses `reference/<target>` when it exists, so `--agents oracle --package X`
  checks the reference for X at $0.

**Schemas.** One field, `target: str | None` (None = discovery), on:
- `TrialResult` (v3 → v4), with a derived `mode` property, so mode and target can't
  disagree;
- `TrialRecord` (v2 → v3) and `RunManifest` (v2 → v3);
- report `Cell`, `CompareRow` and `CompareCell` (report schema v1 → v2).

Older rows load as discovery. The M1 golden rows were rescored to v4; only
`schema_version` and `target: null` changed (checked row by row).

**Reports.**
- Cells are keyed by (scenario, agent, target). Directed and discovery trials are never
  pooled. Discovery cells come first, and a directed cell's title reads "claude-code ·
  directed: croner".
- `compare` matches on target too.
- The badge uses discovery cells (pick rate) when the run has any for the scenario. A run
  with only directed cells for the package shows correct use instead: "agent correct-use ·
  background-jobs · ts-next".
- The M6 Markdown, HTML and terminal snapshots changed only in the "report schema v2"
  header line. The JSON snapshots also gained `"target": null` on every cell and row.

**Prompts cycle first.** `expand` used to deal prompt × persona combos from one shuffled
list of 10, so a 5-trial cell could miss phrasings, and pooled intervals then rest on
fewer than 5 prompts. Now each prompt appears once before any repeats, personas rotate
between rounds, and every combo still appears once before any repeats (property test in
`tests/test_plan.py`). Earlier runs keep their recorded plans; only new plans change.

**Benchmark export.** `stackpicks report --format benchmark` writes
github-action-benchmark `customBiggerIsBetter` entries. Each cell gets one entry for tests
passed, plus picked and correct use for each active package. `range` is the Wilson
half-width in points. Names are stable across runs:
`scenario · agent[ · directed: target] · metric`.

## Consequences

- Directed results answer "given the name, can the agent use it?" (correct use given
  picked). They are not pick shares and never appear in a discovery cell.
- Appending one sentence is a light steer. An agent can still ignore it, and the picked
  rate in a directed cell measures how often it doesn't.
- Hand-written directed tasks per product (supabase/evals' approach) would test deeper
  use. They can be added later as scenarios with `mode: directed`, which the schema
  already allows.
