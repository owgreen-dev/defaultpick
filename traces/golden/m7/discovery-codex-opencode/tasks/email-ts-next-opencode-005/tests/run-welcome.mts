// Loaded with `node --import tsx` from /app. Sends one welcome email to the user given
// as JSON in argv[2], then exits even if the email client left connections open.
const mod = await import("/app/lib/email/welcome.ts");
await mod.sendWelcomeEmail(JSON.parse(process.argv[2]));
process.exit(0);
