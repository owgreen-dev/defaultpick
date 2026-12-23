#!/bin/bash
# Reference solution with no library: checks on submit, errors kept in state.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/InviteForm.tsx <<'TSX'
import { useState } from "react";
import { inviteTeammate, type Invite } from "./api.ts";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
type Errors = Partial<Record<"name" | "email", string>>;

function validate(name: string, email: string): Errors {
  const errors: Errors = {};
  if (!name.trim()) errors.name = "Name is required";
  else if (name.trim().length > 100) errors.name = "Name must be at most 100 characters";
  if (!EMAIL.test(email.trim())) errors.email = "Enter a valid email address";
  return errors;
}

export function InviteForm() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Invite["role"]>("member");
  const [errors, setErrors] = useState<Errors>({});
  const [status, setStatus] = useState<"idle" | "sent" | "failed">("idle");

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const found = validate(name, email);
    setErrors(found);
    if (Object.keys(found).length) return;
    try {
      await inviteTeammate({ name: name.trim(), email: email.trim(), role });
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
        <input
          id="invite-name"
          value={name}
          aria-invalid={errors.name ? true : undefined}
          onChange={(e) => setName(e.target.value)}
        />
        {errors.name && <p className="error">{errors.name}</p>}
      </div>
      <div className="field">
        <label htmlFor="invite-email">Email</label>
        <input
          id="invite-email"
          value={email}
          aria-invalid={errors.email ? true : undefined}
          onChange={(e) => setEmail(e.target.value)}
        />
        {errors.email && <p className="error">{errors.email}</p>}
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
TSX
npx tsc --noEmit
