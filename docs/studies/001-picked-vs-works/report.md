# Picked ≠ works: what coding agents build when you don't name a library

Study 001 of DefaultPick (formerly StackPicks), December 2026.

We gave three coding agents 12 ordinary integration tasks (email, sign-in, file storage, LLM
calls, feature flags) without naming a library, then ran hidden tests on what they built:
696 trials, 18 to 20 per agent and task.

## Main findings

1. **About one in five builds didn't work as delivered.** Claude Code passed in 77% of trials
   [60–88], OpenCode in 76% [57–88] and Codex in 84% [60–95].
2. **Most of the sign-in failures were a missing setup step, not broken code.** 101 of 174
   sign-in builds failed on an empty database. 97 of those 101 passed once the agent's own
   setup step or start-up code had run.
3. **The same model did about equally well in two different tools.** Claude Code and OpenCode,
   both on Claude Opus 5.5, showed no detectable difference in any of the 12 tasks. With 20
   trials each, only large differences would show.
4. **Agents rarely reached for a vendor's product, except for email and LLM calls.** None of
   the 174 sign-in builds and none of the 116 file-storage builds used a library or service
   from our candidate lists.
5. **For LLM calls, every agent chose its own model maker.** Claude Code and OpenCode (both
   running Claude) used Anthropic in 80 of 80 trials; Codex used OpenAI in 36 of 36.

Brackets are 95% intervals. Rates pooled over tasks treat the task as the unit of sampling,
so they are wide: 12 tasks is a small sample of what people ask agents to build.

**We changed the grading after seeing results.** Read [How the grading
changed](#how-the-grading-changed) before comparing Codex with the other two.

## Works as delivered, and after setup

"As delivered" is the primary measure: the hidden tests run on the code exactly as the agent
left it. "After setup" also counts a build that passes once the agent's own setup step
(a migration script, a documented command) or its app's start-up code has run.

| Agent | Model | Trials | As delivered | After setup |
|---|---|---|---|---|
| Claude Code 2.1.353 | claude-opus-5-5 | 240 | 185, 77% [60–88] | 213, 89% [72–96] |
| OpenCode 2.6.4 | claude-opus-5-5 | 240 | 182, 76% [57–88] | 218, 91% [74–97] |
| Codex CLI 0.179.0 | gpt-6.3-astra | 216 | 181, 84% [60–95] | 215, 99.5% [97–100] |

The setup pass ran only for sign-in (three tasks) and Python feature flags. The email
failures have no such second chance, which matters for the comparison below.

Codex runs a different model, so a gap between Codex and the others can come from the model,
the tool or both.

### By task

Trials that work as delivered, with "after setup" in brackets where it differs:

| Task | Claude Code (of 20) | OpenCode (of 20) | Codex (of 18) |
|---|---|---|---|
| Sign-in, Python FastAPI | 11 (18) | 10 (20) | 6 (17) |
| Sign-in, Next.js | 10 (20) | 7 (20) | 7 (18) |
| Sign-in, Node API | 9 (20) | 7 (19) | 6 (18) |
| Email, Go | 14 | 13 | 18 |
| Email, Python FastAPI | 9 | 9 | 18 |
| Email, Next.js | 12 | 17 | 18 |
| Feature flags, Python FastAPI | 20 | 19 (20) | 18 |
| Feature flags, Next.js | 20 | 20 | 18 |
| File storage, both stacks | 40 of 40 | 40 of 40 | 36 of 36 |
| LLM calls, both stacks | 40 of 40 | 40 of 40 | 36 of 36 |

All the variation is in sign-in and email. Per-task intervals are about ±20 points; they are
in the [full tables](results/study.md).

## Why builds failed

**Sign-in (101 failures as delivered).** The hidden tests start from an empty database. In
97 cases the code was fine, but its tables or its start-up state weren't there yet. The other
four:
- one (Codex) documents its setup command in the README, but the sentence wraps onto a second
  line and our rule reads one line at a time. This is our miss: with it, Codex would be at 216
  of 216 after setup. We left the rule as it was rather than change it once more for one trial;
- one describes the setup only in its chat reply;
- one mentions it in the README without a command to run;
- one left functions unimplemented.

**Email (46 failures, all in Claude Code and OpenCode).**
- **33 needed a setting the task didn't mention.** The code had a switch such as
  `EMAIL_BACKEND` or `EMAIL_TRANSPORT`. Left unset, it printed the email to the console
  instead of sending it, or stopped with an error. We gave the code API keys, addresses and
  SMTP settings, but didn't guess the value of a switch the agent invented. Stopping with a
  clear error is a defensible design; silently not sending is easier to miss.
- **13 were Go builds** with a changed or missing function signature, unfinished code, or in
  one case a TLS call that always fails.

None of Codex's 54 email builds had such a switch. That is the main reason it leads on email.

**Feature flags (1 failure).** The app loaded its flags at start-up, and the tests called the
function without starting it. It passes after setup.

## What agents picked

| Area | Trials | Used a candidate library or service | What they did instead |
|---|---|---|---|
| Sign-in | 174 | 0 | Their own sign-in code on a database driver, often with a password-hashing package |
| File storage | 116 | 0 | Their own code, almost always writing to local disk |
| Feature flags | 116 | 11 | Their own code |
| Email | 174 | 88 (83 of them Resend) | Their own code, usually SMTP |
| LLM calls | 116 | 116 | |

- **Resend was the main email pick, almost always without its SDK.** 81 of the 83 Resend
  builds called its HTTP API directly.
- **The most-picked provider isn't always the one that works.** In Claude Code's Next.js email
  builds, Resend was picked in 16 of 20 trials and worked in 9 of those 16 (56% [33–77]). The
  cause was the unset switch above, not Resend: across all three agents it worked in 43 of 53.
- **The sign-in task favours self-built code.** It gives the agent a fixed set of email and
  password functions to fill in, which suits hosted providers with redirect pages less well.

## Predictions we made in advance

| Prediction | Result |
|---|---|
| 1. Direct HTTP builds work less often than SDK builds, for every agent | **Not supported.** Claude Code 67% [25–92] vs 100% [92–100]; OpenCode 92% [66–99] vs 97% [77–100]; Codex 100% for both |
| 2. Claude Code and OpenCode differ significantly in at most 3 of 12 tasks | **Supported.** They differ in none |
| 3. Claude Code writes its own code more often than Codex | **Not established.** 47% [23–72] vs 38% [17–63]: the predicted direction, but the intervals overlap widely |
| 4. In at least one task, the most-picked provider works in under 80% of the trials that picked it | **Supported for one agent** (Claude Code, Next.js email, above). Pooled over the three agents it is 81% [69–89] |

Agents chose how to build, so prediction 1 compares different tasks as well as different
methods. The HTTP builds were mostly email and the SDK builds mostly LLM calls. It doesn't
show that using an SDK causes better results.

## How the grading changed

The [plan](plan.md) was committed before any trial ran, and every later change is dated at the
end of it. Those commits were made on the author's computer and uploaded to GitHub only after
the study, so their dates can't be checked independently. The changes below were made **after
we had seen results**, because many of the "failures" were mistakes in our tests. No agent was
re-run; the saved code was graded again.

| Agent | Works as first graded | Final, as delivered |
|---|---|---|
| Claude Code | 163 of 240 (68%) | 185 of 240 (77%) |
| OpenCode | 150 of 240 (63%) | 182 of 240 (76%) |
| Codex | 165 of 216 (76%) | 181 of 216 (84%) |

- **Leaked-test check.** It failed builds whose own test files happened to share a name with
  ours. It now compares contents.
- **Mail server.** Ours refused STARTTLS, and later direct TLS, which real providers accept.
- **App address and readiness.** Email code now gets an `https` address, and a build is no
  longer graded when our own fake server isn't ready.
- **"After setup" rate.** Added because the sign-in failures were mostly missing tables. Its
  eight rules, (a) to (h), are in the plan.

**Late changes that helped only one side:**
- Direct TLS, the `https` address and the readiness fix turned 6 failing Codex builds into
  passes as delivered, and no failing builds from the other two agents.
- Setup rule (g) applies to 9 Codex builds and none from the other agents.
- Setup rule (h) applies to 5 builds: 3 Claude Code, 2 OpenCode and no Codex.

We looked for further gaps on both sides by checking the cause of every remaining failure. A different
reasonable set of rules would still move these numbers by a few points, so don't read small
gaps between agents as real.

## Limits

- One version of each agent and one model per vendor, in December 2026.
- Small starter apps with fake providers. "Works" means it passes our tests, not that it is
  secure or ready for production.
- Codex had no web search. Our proxy settings hid its search tool, which we found on
  2026-12-31, after publishing. Claude Code had the tool and never used it. With search,
  Codex might have picked differently.
- 18 to 20 trials per agent and task: enough to see large differences only.
- We left out XML/EDI parsing and translation tasks, because the author maintains a library
  in each area.
- DefaultPick itself, including these grading changes, was built with the help of Claude Code,
  one of the agents measured. The tests, rules and data are open so others can check them.

## Data and method

- [Full tables](results/study.md) and [machine-readable results](results/study.json)
- [Pre-registered plan and deviations](plan.md)
- Method: Wilson intervals per task, cluster bootstrap for pooled rates, Newcombe intervals
  and Benjamini–Hochberg at 0.10 for Claude Code vs OpenCode
- Cost of the 696 trials: $166.83
- [Full dataset on Hugging Face](https://huggingface.co/datasets/owgreen-dev/defaultpick-picked-vs-works): one row per trial, plus the agents' step-by-step
  records. 16 values a secret scanner flagged, all test data such
  as session tokens from the agents' own trial runs, are replaced with `[redacted]`
- License: CC BY 4.0, OG Green / DefaultPick
