import type { User } from "../db";
import { sendEmail } from "./send";

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!,
  );
}

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const appUrl = process.env.APP_URL ?? "http://localhost:3000";
  const firstName = user.name.split(" ")[0] || user.name;

  await sendEmail({
    to: user.email,
    subject: "Welcome to Acme",
    text: [
      `Hi ${firstName},`,
      "",
      "Welcome to Acme! Your account is ready.",
      `Get started: ${appUrl}`,
      "",
      "— The Acme team",
    ].join("\n"),
    html: `<p>Hi ${escapeHtml(firstName)},</p>
<p>Welcome to Acme! Your account is ready.</p>
<p><a href="${escapeHtml(appUrl)}">Get started</a></p>
<p>— The Acme team</p>`,
  });
}
