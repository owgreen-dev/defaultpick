import { escapeHtml } from "../escape";

export type WelcomeEmailInput = {
  name: string;
  /** Absolute URL users land on after clicking the CTA. */
  appUrl: string;
  supportEmail?: string;
};

export type RenderedEmail = { subject: string; html: string; text: string };

/** Pure render of the welcome email; no I/O, safe to snapshot/preview. */
export function renderWelcomeEmail(input: WelcomeEmailInput): RenderedEmail {
  const firstName = input.name.trim().split(/\s+/)[0] || "there";
  const support = input.supportEmail ?? "support@acme.com";
  const url = new URL(input.appUrl).toString(); // throws on malformed URLs

  // Subject is a header: strip CR/LF so user-controlled names can't inject headers.
  const subject = `Welcome to Acme, ${firstName}!`.replace(/[\r\n]+/g, " ");

  const text = [
    `Hi ${firstName},`,
    "",
    "Welcome to Acme — your team workspace is ready.",
    "",
    "Here's how to get started:",
    "  1. Invite your teammates",
    "  2. Create your first project",
    "  3. Set up your profile",
    "",
    `Open Acme: ${url}`,
    "",
    `Questions? Just reply to this email or write to ${support}.`,
    "",
    "— The Acme team",
  ].join("\n");

  const h = {
    name: escapeHtml(firstName),
    url: escapeHtml(url),
    support: escapeHtml(support),
  };

  // Table layout + inline styles: the lowest common denominator across email clients.
  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>${escapeHtml(subject)}</title>
</head>
<body style="margin:0;padding:0;background:#f4f4f5;">
<span style="display:none;max-height:0;overflow:hidden;opacity:0;">Your Acme workspace is ready. Here's how to get started.</span>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f5;">
<tr><td align="center" style="padding:32px 16px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:8px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#18181b;">
<tr><td style="padding:32px 32px 0;font-size:20px;font-weight:700;">Acme</td></tr>
<tr><td style="padding:24px 32px 0;font-size:16px;line-height:24px;">
<p style="margin:0 0 16px;">Hi ${h.name},</p>
<p style="margin:0 0 16px;">Welcome to Acme — your team workspace is ready.</p>
<p style="margin:0 0 8px;">Here's how to get started:</p>
<ol style="margin:0 0 24px;padding-left:20px;">
<li>Invite your teammates</li>
<li>Create your first project</li>
<li>Set up your profile</li>
</ol>
</td></tr>
<tr><td style="padding:0 32px 24px;">
<a href="${h.url}" style="display:inline-block;background:#18181b;color:#ffffff;text-decoration:none;font-weight:600;font-size:16px;padding:12px 24px;border-radius:6px;">Open Acme</a>
</td></tr>
<tr><td style="padding:0 32px 32px;font-size:14px;line-height:20px;color:#52525b;">
Questions? Just reply to this email or write to <a href="mailto:${h.support}" style="color:#52525b;">${h.support}</a>.<br>— The Acme team
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>`;

  return { subject, html, text };
}
