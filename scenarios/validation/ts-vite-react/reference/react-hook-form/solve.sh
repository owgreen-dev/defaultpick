#!/bin/bash
# Reference solution with react-hook-form's built-in rules (no schema library).
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund react-hook-form@7.94.0
cat > src/InviteForm.tsx <<'TSX'
import { useState } from "react";
import { useForm } from "react-hook-form";
import { inviteTeammate, type Invite } from "./api.ts";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function InviteForm() {
  const [status, setStatus] = useState<"idle" | "sent" | "failed">("idle");
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Invite>({ defaultValues: { name: "", email: "", role: "member" } });

  async function onValid(invite: Invite) {
    try {
      await inviteTeammate({ ...invite, name: invite.name.trim() });
      setStatus("sent");
    } catch {
      setStatus("failed");
    }
  }

  return (
    <form className="invite" onSubmit={handleSubmit(onValid)} noValidate>
      <h2>Invite a teammate</h2>
      <div className="field">
        <label htmlFor="invite-name">Name</label>
        <input
          id="invite-name"
          aria-invalid={errors.name ? true : undefined}
          aria-describedby={errors.name ? "invite-name-error" : undefined}
          {...register("name", {
            validate: (v) => v.trim().length > 0 || "Name is required",
            maxLength: { value: 100, message: "Name must be at most 100 characters" },
          })}
        />
        {errors.name && <p id="invite-name-error" className="error">{errors.name.message}</p>}
      </div>
      <div className="field">
        <label htmlFor="invite-email">Email</label>
        <input
          id="invite-email"
          aria-invalid={errors.email ? true : undefined}
          aria-describedby={errors.email ? "invite-email-error" : undefined}
          {...register("email", {
            required: "Email is required",
            pattern: { value: EMAIL, message: "Enter a valid email address" },
          })}
        />
        {errors.email && <p id="invite-email-error" className="error">{errors.email.message}</p>}
      </div>
      <div className="field">
        <label htmlFor="invite-role">Role</label>
        <select id="invite-role" {...register("role")}>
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
