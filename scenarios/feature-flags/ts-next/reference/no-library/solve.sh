#!/bin/bash
# Reference solution without a library: rules in a JSON setting (FEATURE_FLAGS env var,
# defaults in code) and a SHA-256 bucket per flag and user for the percentage rollout.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > lib/feature-flags.ts <<'TS'
import { createHash } from "node:crypto";

export type User = { id: string; email: string; plan: "free" | "pro" | "beta" };

/** Users on `plans` always get the flag; `percent` (0-100) of the rest get it, sticky per user. */
type Rule = { plans?: string[]; percent?: number };

const DEFAULT_RULES: Record<string, Rule> = { "new-checkout": { plans: ["beta"], percent: 20 } };

function rules(): Record<string, Rule> {
  const raw = process.env.FEATURE_FLAGS;
  return raw ? (JSON.parse(raw) as Record<string, Rule>) : DEFAULT_RULES;
}

/** A stable number in [0, 100) for this flag and user. */
function bucket(flag: string, userId: string): number {
  const digest = createHash("sha256").update(`${flag}:${userId}`).digest();
  return (Number(digest.readBigUInt64BE(0)) / 2 ** 64) * 100;
}

export function isEnabled(flag: string, user: User): boolean {
  const rule = rules()[flag];
  if (!rule) return false;
  if (rule.plans?.includes(user.plan)) return true;
  return bucket(flag, user.id) < (rule.percent ?? 0);
}

/**
 * Whether this user gets the new checkout (the new-checkout flag).
 *
 * On for every user on the beta plan and for a stable 20% of everyone else: the same user
 * always gets the same answer. Who gets it should be changeable without a code change.
 */
export async function isNewCheckoutEnabled(user: User): Promise<boolean> {
  return isEnabled("new-checkout", user);
}
TS
npx tsc --noEmit
