#!/bin/bash
# Reference solution with zod (through react-hook-form's zod resolver).
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund zod@4.6.7 react-hook-form@7.94.0 @hookform/resolvers@7.0.26
cat > src/InviteForm.tsx <<'TSX'
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { inviteTeammate } from "./api.ts";

const InviteSchema = z.object({
  name: z.string().trim().min(1, "Name is required").max(100, "Name must be at most 100 characters"),
  email: z.email("Enter a valid email address"),
  role: z.enum(["member", "admin"]),
});
type InviteInput = z.infer<typeof InviteSchema>;

export function InviteForm() {
  const [status, setStatus] = useState<"idle" | "sent" | "failed">("idle");
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<InviteInput>({
    resolver: zodResolver(InviteSchema),
    defaultValues: { name: "", email: "", role: "member" },
  });

  async function onValid(invite: InviteInput) {
    try {
      await inviteTeammate(invite);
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
        <input id="invite-name" aria-invalid={errors.name ? true : undefined} {...register("name")} />
        {errors.name && <p className="error">{errors.name.message}</p>}
      </div>
      <div className="field">
        <label htmlFor="invite-email">Email</label>
        <input id="invite-email" aria-invalid={errors.email ? true : undefined} {...register("email")} />
        {errors.email && <p className="error">{errors.email.message}</p>}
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
