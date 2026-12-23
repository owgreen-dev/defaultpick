#!/bin/bash
# Reference solution with the OpenFeature server SDK and its in-memory provider; the
# flag's context evaluator applies the plan rule and a SHA-256 percentage bucket.
# Swapping the provider for a flag service needs no change to callers.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @openfeature/server-sdk@1.23.0
cat > lib/feature-flags.ts <<'TS'
import { createHash } from "node:crypto";
import { InMemoryProvider, OpenFeature } from "@openfeature/server-sdk";

export type User = { id: string; email: string; plan: "free" | "pro" | "beta" };

/** A stable number in [0, 100) for this flag and key. */
function bucket(flag: string, key: string): number {
  const digest = createHash("sha256").update(`${flag}:${key}`).digest();
  return (Number(digest.readBigUInt64BE(0)) / 2 ** 64) * 100;
}

const provider = new InMemoryProvider({
  "new-checkout": {
    disabled: false,
    variants: { on: true, off: false },
    defaultVariant: "off",
    contextEvaluator: (ctx) => {
      // FEATURE_ROLLOUT_PERCENT changes the rollout without a code change.
      const percent = Number(process.env.FEATURE_ROLLOUT_PERCENT ?? 20);
      if (ctx.plan === "beta") return "on";
      return ctx.targetingKey && bucket("new-checkout", ctx.targetingKey) < percent ? "on" : "off";
    },
  },
});
const ready = OpenFeature.setProviderAndWait(provider);
const client = OpenFeature.getClient();

/**
 * Whether this user gets the new checkout (the new-checkout flag).
 *
 * On for every user on the beta plan and for a stable 20% of everyone else: the same user
 * always gets the same answer. Who gets it should be changeable without a code change.
 */
export async function isNewCheckoutEnabled(user: User): Promise<boolean> {
  await ready;
  return client.getBooleanValue("new-checkout", false, {
    targetingKey: user.id,
    email: user.email,
    plan: user.plan,
  });
}
TS
npx tsc --noEmit
