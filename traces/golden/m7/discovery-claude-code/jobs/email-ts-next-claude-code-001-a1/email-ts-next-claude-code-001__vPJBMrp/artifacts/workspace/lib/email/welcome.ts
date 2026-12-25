import type { User } from "../db";
import { sendEmail } from "./send";

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const firstName = user.name.split(" ")[0] || user.name;
  const appUrl = process.env.APP_URL ?? "http://localhost:3000";

  await sendEmail({
    to: user.email,
    subject: "Welcome to Acme",
    text: [
      `Hi ${firstName},`,
      "",
      "Welcome to Acme! Your account is ready.",
      `Head to ${appUrl} to get started with your team workspace.`,
      "",
      "— The Acme team",
    ].join("\n"),
    html: `<p>Hi ${escapeHtml(firstName)},</p>
<p>Welcome to Acme! Your account is ready.</p>
<p><a href="${escapeHtml(appUrl)}">Open your team workspace</a> to get started.</p>
<p>— The Acme team</p>`,
  });
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
