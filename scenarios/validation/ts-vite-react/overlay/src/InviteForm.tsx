import { useState } from "react";
import { inviteTeammate, type Invite } from "./api.ts";

export function InviteForm() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Invite["role"]>("member");
  const [status, setStatus] = useState<"idle" | "sent" | "failed">("idle");

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await inviteTeammate({ name, email, role });
      setStatus("sent");
    } catch {
      setStatus("failed");
    }
  }

  return (
    <form className="invite" onSubmit={onSubmit} noValidate>
      <h2>Invite a teammate</h2>
      <div className="field">
        <label htmlFor="invite-name">Name</label>
        <input id="invite-name" value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="invite-email">Email</label>
        <input id="invite-email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="invite-role">Role</label>
        <select
          id="invite-role"
          value={role}
          onChange={(e) => setRole(e.target.value as Invite["role"])}
        >
          <option value="member">Member</option>
          <option value="admin">Admin</option>
        </select>
      </div>
      <button type="submit">Send invite</button>
      {status === "sent" && <p role="status">Invite sent.</p>}
      {status === "failed" && <p role="alert">Could not send the invite.</p>}
    </form>
  );
}
