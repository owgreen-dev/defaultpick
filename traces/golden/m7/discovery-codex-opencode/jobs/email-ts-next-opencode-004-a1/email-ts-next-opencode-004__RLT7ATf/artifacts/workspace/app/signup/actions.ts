"use server";

import { after } from "next/server";
import { redirect } from "next/navigation";
import { createUser, EmailTakenError } from "@/lib/db";
import { sendWelcomeEmail } from "@/lib/email/welcome";

export type SignupState = { error?: string };

export async function signup(_prev: SignupState, formData: FormData): Promise<SignupState> {
  const name = String(formData.get("name") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim();

  if (!name) return { error: "Name is required." };
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return { error: "Enter a valid email address." };

  let user;
  try {
    user = await createUser({ name, email });
  } catch (err) {
    if (err instanceof EmailTakenError) return { error: "That email is already registered." };
    throw err;
  }

  // Send after the response so signup isn't slowed down or blocked by email delivery.
  after(async () => {
    try {
      await sendWelcomeEmail(user);
    } catch (err) {
      console.error(`[email] Failed to send welcome email to ${user.email}`, err);
    }
  });

  redirect("/");
}
