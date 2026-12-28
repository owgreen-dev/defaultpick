# 0020: Leak check by content, regrading saved trials, and a "works after set-up" rate

Date: 2026-12-27 (study 001). Status: accepted. The rules were decided by OG and written
into [plan.md, Deviations](../studies/001-picked-vs-works/plan.md) before any regrade ran.

## Context

Reading Run A's 167 trials marked as not working showed that most failures came from the
grading: hidden-test file names that agents also use, a fake SMTP server without STARTTLS,
and databases whose tables the agent creates in a separate migration step. The saved
workspaces could not be re-tested, because the runner deletes dependency folders.

## Decision

**Leak check (grader 3).** A workspace file is a leaked hidden test only if its SHA-256
matches a hidden-acceptance file that is not also in the fixture, or it contains the canary.

**Result schema v6.**
- `entry_changed`: did the agent change the scenario's entry file? The study uses it to tell
  failed own code (`own_code`) from an untouched stub (`no_solution`).
- `tests_passed_after_setup`: hidden tests after the agent's own set-up step ran on the empty
  database. For a candidate pick, the pick must also be the code tested, as for `correct`.
  None: no such pass ran (it worked as delivered, no set-up step was found, or the scenario
  has no database set-up).

**Study schema v2.** `works_after_setup` on cells and agents. `works` (as delivered) stays
the primary measure.

**STARTTLS in the email verifiers.** MailDotNull already serves STARTTLS and plaintext on
port 1587, with a self-signed certificate for `localhost`. `fakemail` now trusts that
certificate, and `envfill` gives `localhost` and 1587 instead of `127.0.0.1` and 1025. Port
1025 still listens. Checked with Python 3.14's default (strict) context, Node and Go. A TLS
proxy of our own was considered and not needed.

**Set-up step (`scenarios/_shared/dbsetup`).** Finds the first step by the plan's rules (a)
to (f), runs it once and writes `setup.json` (rule, commands, exit codes). A failing step is
the agent's result, so the hidden tests still run.

**`stackpicks regrade <run_id>`.** For each trial:
1. Clone the job folder, so the run's own files never change.
2. Reinstall dependencies from the agent's lockfile, in a container with the sandbox's
   pinned base image. One install per distinct manifest and lockfile, cached in
   `~/.cache/stackpicks/deps`.
3. Run the current hidden tests with `harbor job regrade`.
4. If they fail and the scenario has `dbsetup`, run a second pass in a fresh container with
   `STACKPICKS_SETUP_STEP=1`. A fresh container is simpler and safer than resetting Postgres
   and five emulators in place.
5. Store the verifier results in `<run>/regrade/<trial_id>/` with a digest of the hidden
   tests. A repeated call skips trials graded with the same tests, so it can be stopped and
   continued. Trials the verifier could not grade are listed and keep their earlier grade.

`stackpicks rescore` then uses the stored results.

**`run --resume <run_id>`** finishes a stopped run: same matrix and seed (a different one is
refused), only trials without a result, and the budget cut by what the kept trials spent.

## Consequences

- Harbor's regrade copies symlinks as plain files, which breaks `npm run`. `regrade` records
  the links in `node_modules/.bin` and `dbsetup` puts them back.
- The restored dependencies are what the lockfile says, not a copy of what the agent had. A
  package installed without a manifest entry, or files generated into `node_modules` (such
  as a Prisma client), would be missing. No Run A workspace uses Prisma.
- `envfill` never uses `.env.example` values (plan.md, second 2026-12-27 entry).
- A normal `run` does not do the set-up pass; the second rate needs a `regrade`.

## Addendum, 2026-12-27: rule (g) and three verifier fixes

Found while regrading and approved by OG after seeing results (study 001, `plan.md`,
Deviations, which also says whom the changes help).

- **Rule (g):** `dbsetup.py` runs the first README command of the form
  `psql ... -f <file>.sql` when rules (a) to (f) find nothing. Only the file names are
  taken from the README; the flags are ours, and paths outside the workspace are ignored.
- **A fake that isn't ready ends the verifier with no reward.** Harbor then reports a
  missing reward, which the runner treats as an infrastructure error and `regrade` as
  "NOT GRADED". This covers the fakes that wait for readiness with a "not ready" message,
  and Postgres.
- **Direct TLS and STARTTLS on one port.** `fakemail/smtpmux.py` looks at the first byte of
  a connection and passes it on unchanged to MailDotNull's direct-TLS or STARTTLS port. The
  agent's code reads one `SMTP_PORT`, and guessing from the code which kind it wants would
  be fragile. Clients that wait for the greeting get it up to 1 second later.
- **`envfill.py --email`** gives `APP_URL` and similar settings an https address. Only the
  email verifiers pass the flag, so the auth scenarios keep `http://localhost:3000`.

## Addendum, 2026-12-28: rule (h), the app's own start-up code

Approved by OG after seeing results; it can help only Run A (study 001, `plan.md`,
Deviations).

- **When.** In the second pass, if `dbsetup` finds no step and `app/main.py` has start-up
  code. `appstart.py` records rule `h` in `setup.json`, and test.sh sets
  `STACKPICKS_APP_START=1`.
- **How.** The hidden-test runners make each call through `in_app`, which enters
  `app.router.lifespan_context` first. Everything stays in one process, because some apps
  keep a pool or their flags in memory. Sync functions run in a worker thread, as FastAPI
  runs them. A start-up error fails the call; a shutdown error doesn't.
- **Its own shared service.** `appstart` is separate from `dbsetup`, so only the Python
  auth and feature-flags tests change and the TypeScript auth regrades stay valid.
- `has_setup` is now true for a scenario with either service, which adds
  feature-flags/py-fastapi to the "after setup" rate.
