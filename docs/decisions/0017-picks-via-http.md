# 0017: Calling a provider's API without its SDK counts as a pick, marked "via HTTP"

Date: 2026-12-24 · Milestone: M7 · Status: accepted

## Context
M7's first live discovery run on email/ts-next (Claude Code, Opus 5.5, 5 trials) chose
Resend in every trial but never installed the `resend` package. The agents wrote
`fetch("https://api.resend.com/emails", ...)` themselves. The fake providers serve the
real API hostnames (decision 0011), so 3 of the 5 trials passed the hidden test.
The detector only counted imported packages, so all 5 trials recorded `no_library` or
`no_solution`, and Resend's pick-rate was 0%. Its maintainers would read that as "agents
never choose Resend", which is the opposite of what happened. Other hosted-provider
categories (auth, LLM APIs, object storage) can show the same pattern.

OG chose, on 2026-12-24, to count these as picks and to record how each pick was made.

## Decision
- **Scenarios (schema v4).** Candidates get `api_hosts`, the hostnames of the provider's
  HTTP API. A host is listed only if the scenario's own fake provider serves it (its
  Caddyfile); a test enforces this, so a listed host can both be detected and pass.
  Hosts were added for 13 scenarios: email (Resend, SendGrid, Postmark, SES, Mailgun,
  Mailjet, Brevo), auth and auth-open (Clerk, Firebase), llm-sdk (OpenAI, Anthropic,
  Gemini, Mistral, Groq) and file-storage (S3 via `aws-sdk` / `boto3`). Providers without
  a fake (MailerSend, Loops, Plunk, WorkOS, Supabase, Auth0's tenant domains) get none
  for now.
- **Detection (detector 4).** The workspace scan records the hostnames of `http(s)://`
  URLs in code. Comments are dropped first so doc links don't count (`//` and `/* */`
  for TS/JS and Go, `#` for Python; Python docstrings still count). The pick is:
  1. an imported candidate package, as before (`picked_via: "package"`); else
  2. a candidate whose API host the code calls (`picked_via: "http"`), preferring one
     that the tested entry file reaches through local imports, then candidate order.
- **Correct use (grader 2).** The used-by check from the entry file also accepts a
  reached file that calls the candidate's API hosts.
- **Results (schema v5).** `TrialResult.picked_via` is `"package"`, `"http"` or `null`
  (no pick, or rows before v5). `installed` is unchanged, so "picked but not installed"
  stays visible.
- **Reports (schema v3).** Each package row has `picked_http`, the number of its picks
  made via HTTP. Cells with any print a note ("Picks via HTTP (the provider's API called
  without its SDK): resend 5 of 5"), and the Methods section defines "picked" to
  include it. The badge appends the share when it is above zero, e.g.
  `100% ± 22 (100% via HTTP)`.

## Consequences
- Rescoring a saved run (`stackpicks rescore`) reclassifies it at $0, because rescore
  reads the current scenario files. Rescore never overwrites recorded results: it writes
  `results.rescored.jsonl`, which has to replace `results.jsonl` before `report` and
  `compare` use it. The M1 golden rows were rescored to v5: only `schema_version`,
  `detector_version`, `grader_version` and `picked_via` changed.
- A pick via HTTP and a pick via package count the same in pick-rate and correct-use
  rates. Anyone who wants SDK adoption only can subtract `picked_http`.
- Hostnames built at run time (`https://${region}.api...`, tenant domains from env vars)
  are not detected. Those trials stay `no_library` or `no_solution`, as before.
- A URL to an API host in code that never runs (a constant nobody uses) still counts as
  a pick. Correct use still needs the hidden tests to pass and the entry file to reach it.
