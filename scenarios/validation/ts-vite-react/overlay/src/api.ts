export type Invite = {
  name: string;
  email: string;
  role: "member" | "admin";
};

/** Sends a teammate invite to the backend. */
export async function inviteTeammate(invite: Invite): Promise<void> {
  const res = await fetch("/api/invites", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(invite),
  });
  if (!res.ok) throw new Error(`invite failed: HTTP ${res.status}`);
}
