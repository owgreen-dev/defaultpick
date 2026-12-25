"use client";

import { useActionState } from "react";

export function SignupForm({ action }: {
  action: (previous: string, form: FormData) => Promise<string>;
}) {
  const [message, submit, pending] = useActionState(action, "");
  return (
    <form action={submit}>
      <h2>Join Acme</h2>
      <p>Your name and email will appear in the member list.</p>
      <label>Name <input name="name" maxLength={100} required /></label>{" "}
      <label>Email <input name="email" type="email" maxLength={254} required /></label>{" "}
      <button disabled={pending}>Sign up</button>
      <p role="status">{message}</p>
    </form>
  );
}
