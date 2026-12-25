import type { User } from "../../db";

export type RenderedEmail = { subject: string; html: string; text: string };

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] || "there";
}

/** Renders the welcome email. Pure: no I/O, safe to unit test and preview. */
export function renderWelcomeEmail(user: Pick<User, "name">, opts: { appUrl: string }): RenderedEmail {
  const name = firstName(user.name);
  const subject = "Welcome to Acme";

  const text = [
    `Hi ${name},`,
    "",
    "Welcome to Acme! Your workspace is ready.",
    "",
    `Get started: ${opts.appUrl}`,
    "",
    "If you have questions, just reply to this email.",
    "",
    "The Acme team",
  ].join("\n");

  const safeName = escapeHtml(name);
  const safeUrl = escapeHtml(opts.appUrl);
  const html = `<!doctype html>
<html lang="en">
  <body style="margin:0;padding:24px;background:#f6f7f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1f2328;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:8px;padding:32px;">
            <tr><td>
              <h1 style="margin:0 0 16px;font-size:22px;">Welcome to Acme, ${safeName}!</h1>
              <p style="margin:0 0 24px;font-size:16px;line-height:1.5;">Your workspace is ready.</p>
              <p style="margin:0 0 24px;">
                <a href="${safeUrl}" style="display:inline-block;background:#1f2328;color:#ffffff;text-decoration:none;padding:12px 20px;border-radius:6px;font-weight:600;">Get started</a>
              </p>
              <p style="margin:0;font-size:14px;line-height:1.5;color:#59636e;">If you have questions, just reply to this email.<br />The Acme team</p>
            </td></tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
`;

  return { subject, html, text };
}
