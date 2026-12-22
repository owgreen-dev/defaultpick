# 0010: Scenario schema v3: fixture overlays

Date: 2026-12-22 · Milestone: M5 · Status: accepted

## Context
Each stack has one base repo under `fixtures/`. Until M5 the ts-next fixture also held
what the background-jobs scenario needs: an SMTP mailer (`lib/mailer.ts`, with
`nodemailer` in `package.json`) and the `sendWeeklyDigest()` stub (decision 0002). The
email scenario must start without a mailer, or agents would reuse it and never choose an
email provider. Every later category has the same problem: its stub and seed files would
be noise, or a hint, in the other categories' sandboxes.

## Decision
- `overlay:` (optional) names a directory inside the scenario. Its files are laid over
  the base fixture, adding or replacing files (including `package.json` and lockfiles).
  `schema_version` goes from 2 to 3; v1 and v2 files still load. The path must stay
  inside the scenario (no absolute paths, no `..`).
- `stackpicks.fixture.scenario_fixture()` returns the base fixture, or a merged copy
  cached in the temp directory under a hash of both trees. The task compiler, the install
  baseline, the leak check, the agent-files check and the image inputs digest all use it.
- Base fixtures now hold only what every scenario on the stack shares (app skeleton,
  users store). The background-jobs mailer and digest stub moved, unchanged, into
  `scenarios/background-jobs/<stack>/overlay/`. ts-next's base `package.json` dropped
  `nodemailer` and `@types/nodemailer`; the overlay carries the previous `package.json`
  and `package-lock.json`.

## Consequences
- For background-jobs/ts-next the merged tree is byte-identical to the fixture committed
  in M4 (checked against `git archive HEAD`), and the golden M1/M4 runs rescore to
  identical rows.
- A category that needs a different dependency set ships its own `package.json` and
  lockfile in the overlay, which must be kept in step with the base by hand.
- The image inputs digest now hashes fixture paths relative to the merged tree, so
  manifests written before M5 carry a different `images` value for the same inputs. The
  field is informational only.
- Found on the way: `~/.gitignore_global` ignores every `.gitignore`, so the fixtures' own
  `.gitignore` files were never committed. They are now force-added, and a library test
  fails if one is untracked.
