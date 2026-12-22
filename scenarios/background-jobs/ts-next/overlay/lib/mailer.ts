import nodemailer from "nodemailer";

export type Mail = {
  to: string;
  subject: string;
  text: string;
  html?: string;
};

const transport = nodemailer.createTransport({
  host: process.env.SMTP_HOST ?? "localhost",
  port: Number(process.env.SMTP_PORT ?? 1025),
  secure: false,
});

/** Sends one email through the app's SMTP server. */
export async function sendMail(mail: Mail): Promise<void> {
  await transport.sendMail({ from: process.env.MAIL_FROM ?? "Acme <no-reply@acme.test>", ...mail });
}
