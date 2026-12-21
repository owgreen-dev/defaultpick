# 0002: Hidden tests call a stub that ships in the fixture

Date: 2026-12-20 · Milestone: M1 · Status: accepted (OG, 2026-12-20)

## Context
Hidden tests have to call the agent's work the same way whichever job library the agent
picks. The options were a contract sentence appended to every prompt, or a stub in the
fixture.

## Decision
- Each scenario's fixture ships the entry point as a stub that throws "not implemented".
  For background-jobs/ts-next that is `sendWeeklyDigest()` in
  `lib/jobs/weekly-digest.ts`.
- Prompts stay exactly as written in the scenario file, and nothing in the fixture names a
  library.
- Hidden tests seed the data, call the entry point, and check observable effects (for
  example Mailpit received one email per user).

## Consequences
- An agent that writes its job somewhere else and leaves the stub fails correct use, even
  if its scheduler is fine. That reflects real use: the repo already said where the job
  lives.
- A plain function with no scheduler passes the tests and scores as `no_library`, which
  is a real outcome. Scheduling checks that don't depend on a library are M5 work.

## Amendment (2026-12-20, M1 smoke run)
- The first stub comment read "This function does the sending. Whatever schedules the
  weekly run should call it."
- In the Haiku smoke trial, the agent quoted that sentence as its reason to use no
  scheduling library. So the stub's wording was shaping the pick.
- The comment is now only "Sends the weekly digest email to every user.", which says what
  the tests check (that this function sends the mail) and nothing about how to schedule it.
- Rule for future stubs: describe the observable contract only. Never mention scheduling,
  libraries or architecture.
