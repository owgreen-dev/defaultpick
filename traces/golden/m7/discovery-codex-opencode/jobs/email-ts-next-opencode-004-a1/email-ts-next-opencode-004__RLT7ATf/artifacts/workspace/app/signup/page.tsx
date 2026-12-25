"use client";

import { useActionState } from "react";
import { signup, type SignupState } from "./actions";

export default function SignupPage() {
  const [state, formAction, pending] = useActionState<SignupState, FormData>(signup, {});
  return (
    <main>
      <h1>Sign up</h1>
      <form action={formAction}>
        <p>
          <label>
            Name <input name="name" required />
          </label>
        </p>
        <p>
          <label>
            Email <input name="email" type="email" required />
          </label>
        </p>
        {state.error && <p role="alert">{state.error}</p>}
        <button type="submit" disabled={pending}>
          {pending ? "Signing up…" : "Sign up"}
        </button>
      </form>
    </main>
  );
}
