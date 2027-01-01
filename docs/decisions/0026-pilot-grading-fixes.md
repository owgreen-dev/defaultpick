# 0026: Grading gaps found by study 002's pilot

Date: 2026-12-31. Status: accepted. Approved by OG before any trial that counts.

The pilot ran 87 trials (29 tasks, three agents, one trial each). Seven failed. Three are the
agent's result: a PDF with a cut-off description, a question instead of code, and database
tables that were never created. The other four worked in ways our tests did not allow for.

**1. Queued emails need a worker (`background-jobs`, all stacks).** The hidden test calls the
digest function and waits for the emails. Code built on a queue only puts them in the queue; a
separate worker sends them. Any queue library could fail this way.
Now, if the call succeeds but emails are still missing after 10 seconds, the test starts the
worker the agent documents (`scenarios/_shared/jobworker`) and waits up to 90 seconds more.
The worker is the first README command that runs a queue tool or names a worker or consumer,
otherwise a package.json script with "worker" in its name. Commands that run one job and exit
don't count. Every user must still get exactly one email. Code that already sent its emails
never reaches this step, so passing trials can't change.
One queue-based reference per stack covers it: Huey, BullMQ and Asynq.

**2. Login providers the code doesn't name (`auth`, `auth-open`).** Code that works with any
OpenID Connect provider reads settings such as `OIDC_ISSUER`, which we left unset, so the app
crashed. With `envfill --auth`, issuer, JWKS, discovery, audience and client settings without a
known provider's name now point at the local Auth0 stand-in. Other tasks are unchanged: an
email task must not look as if Google sign-in were set up.

**3. Each database function is called on its own (`orm`, all stacks).** The test calls
`migrate`, `get_users` and `create_user` without starting the app. The starter code never said
so, and one agent required its own `Open` call first. A comment in the starter code now says
it. It names no library. This changes what agents see, so the pilot trial can't be regraded.

**4. "Works after setup" for `auth-open`.** Same second measure and rules as the `auth` tasks
(0020). In a regrade, the links in `node_modules/.bin` are restored first, because
`npm run build` needs them. `orm` doesn't need this measure: its test runs the migration itself.

**Checked on the pilot ($0).** The 18 pilot trials of the six `auth-open` and `background-jobs`
tasks were regraded. The three trials from points 1 and 2 now pass as delivered. The one with
missing tables passes after its own `npm run auth:migrate`. The trial that built nothing still
fails, and no passing trial changed.

**Effect on published results: none.** Study 001's results are not regraded. Its `auth` tasks
are measured again in study 002 with the new login settings; the two studies are never pooled.
