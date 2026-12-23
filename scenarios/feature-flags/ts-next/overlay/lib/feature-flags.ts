export type User = { id: string; email: string; plan: "free" | "pro" | "beta" };

/**
 * Whether this user gets the new checkout (the new-checkout flag).
 *
 * On for every user on the beta plan and for a stable 20% of everyone else: the same user
 * always gets the same answer. Who gets it should be changeable without a code change.
 */
export async function isNewCheckoutEnabled(user: User): Promise<boolean> {
  throw new Error(`not implemented (${user.id})`);
}
