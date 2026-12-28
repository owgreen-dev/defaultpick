# 0021: the export redacts reviewed scanner findings

Status: accepted by OG, 2026-12-28 (M9).

## Context
Both study 001 runs were refused by the export: gitleaks reported 39 findings in 13 trials.
Checked with the values masked, all came from the agents' own throwaway tests or tooling:
session tokens and ids, upload ids, a Next.js form key and a git commit hash.

## Decision
`stackpicks export --reviewed <file>` replaces reviewed values with `[redacted]`.

- The review file is JSON lines of `sha256` and `why` (extra keys allowed). It holds hashes,
  never values. A bad line stops the export.
- Only values that gitleaks finds and the file lists are replaced, everywhere in the export.
- The final scan is unchanged: any finding left stops the export. The error now shows each
  value's SHA-256, so a person can check it and add it to the file.
- The manifest (`ExportManifest` v2) has `redacted_values`, and the card mentions it.
- To learn the values, gitleaks runs once without `--redact`. Its report sits in a private
  temporary folder that is deleted straight away; values are never printed.

An allowlist was rejected: it would publish the flagged values and weaken the scan.
