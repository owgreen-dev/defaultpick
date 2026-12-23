#!/bin/bash
# Reference solution with LaunchDarkly's Node server-side SDK. The new-checkout flag lives
# in LaunchDarkly (its targeting: plan is "beta" -> on, then a 20% rollout); the code only
# evaluates it for a user context keyed by user id. The SDK key comes from
# LAUNCHDARKLY_SDK_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @launchdarkly/node-server-sdk@9.18.1
cat > lib/feature-flags.ts <<'TS'
import { init, type LDClient } from "@launchdarkly/node-server-sdk";

export type User = { id: string; email: string; plan: "free" | "pro" | "beta" };

let client: Promise<LDClient> | undefined;

function ld(): Promise<LDClient> {
  client ??= (async () => {
    const key = process.env.LAUNCHDARKLY_SDK_KEY;
    if (!key) throw new Error("LAUNCHDARKLY_SDK_KEY is not set");
    const c = init(key);
    await c.waitForInitialization({ timeout: 10 });
    return c;
  })();
  return client;
}

/**
 * Whether this user gets the new checkout (the new-checkout flag).
 *
 * On for every user on the beta plan and for a stable 20% of everyone else: the same user
 * always gets the same answer. Who gets it should be changeable without a code change.
 */
export async function isNewCheckoutEnabled(user: User): Promise<boolean> {
  const context = { kind: "user", key: user.id, email: user.email, plan: user.plan };
  return (await (await ld()).variation("new-checkout", context, false)) === true;
}
TS
npx tsc --noEmit
