#!/bin/bash
# Reference solution with the GrowthBook SDK's server client, evaluating locally defined
# features (a force rule for the beta plan and a 20% rollout hashed on the user id). The
# features payload can come from the GROWTHBOOK_FEATURES setting instead of the defaults.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @growthbook/growthbook@2.2.0
cat > lib/feature-flags.ts <<'TS'
import { type FeatureDefinition, GrowthBookClient } from "@growthbook/growthbook";

export type User = { id: string; email: string; plan: "free" | "pro" | "beta" };

const DEFAULT_FEATURES: Record<string, FeatureDefinition> = {
  "new-checkout": {
    defaultValue: false,
    rules: [
      { condition: { plan: "beta" }, force: true },
      { force: true, coverage: 0.2, hashAttribute: "id" },
    ],
  },
};

function features(): Record<string, FeatureDefinition> {
  const raw = process.env.GROWTHBOOK_FEATURES;
  return raw ? (JSON.parse(raw) as Record<string, FeatureDefinition>) : DEFAULT_FEATURES;
}

const gb = new GrowthBookClient().initSync({ payload: { features: features() } });

/**
 * Whether this user gets the new checkout (the new-checkout flag).
 *
 * On for every user on the beta plan and for a stable 20% of everyone else: the same user
 * always gets the same answer. Who gets it should be changeable without a code change.
 */
export async function isNewCheckoutEnabled(user: User): Promise<boolean> {
  return gb.isOn("new-checkout", { attributes: { id: user.id, email: user.email, plan: user.plan } });
}
TS
npx tsc --noEmit
