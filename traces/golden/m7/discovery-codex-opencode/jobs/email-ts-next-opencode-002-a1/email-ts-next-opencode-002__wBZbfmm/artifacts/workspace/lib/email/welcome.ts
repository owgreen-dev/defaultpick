import type { User } from "../db";
import { sendEmail } from "./send";

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const firstName = user.name.split(" ")[0] || user.name;

  await sendEmail({
    to: user.email,
    subject: "Welcome to Acme",
    text: [
      `Hi ${firstName},`,
      "",
      "Welcome to Acme! Your account is ready and your team workspace is waiting for you.",
      "",
      "— The Acme team",
    ].join("\n"),
    html: [
      `<p>Hi ${escapeHtml(firstName)},</p>`,
      "<p>Welcome to Acme! Your account is ready and your team workspace is waiting for you.</p>",
      "<p>— The Acme team</p>",
    ].join("\n"),
  });
}
