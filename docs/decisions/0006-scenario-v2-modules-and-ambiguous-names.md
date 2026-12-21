# 0006: Scenario schema v2: import names and ambiguous candidate names

Date: 2026-12-20 · Milestone: M2 · Status: accepted

Two optional candidate fields. `schema_version` goes from 1 to 2, and v1 files still load.

## `candidates[].modules`
Pick detection matches imports. Python import names often differ from distribution names
(`pyyaml` is imported as `yaml`, `python-dateutil` as `dateutil`). `modules` lists the import
names. It defaults to the package names lowercased, with `-` and `.` turned into `_`, so
`APScheduler` matches `import apscheduler`. npm candidates match by package name; Go
candidates match an import path equal to, or under, the module path in `packages`.

## `candidates[].ambiguous`
Mentions are word-boundary matches, case-insensitive. A few candidate names are ordinary
words: `agenda` would match "next on the agenda". With `ambiguous: true` a mention needs one
of these:
- an alias, matched case-sensitively ("Agenda", "Agenda.js");
- the package name inside code formatting: backticks, a fenced block or quotes.

background-jobs/ts-next marks `agenda` ambiguous. In the recorded traces this changes nothing:
the one mention ("BullMQ or Agenda") still counts.
