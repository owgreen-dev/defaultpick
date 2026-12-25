import { processWelcomeEmails } from "../lib/email/process";

console.log(await processWelcomeEmails(process.env.WELCOME_FILE ?? "data/welcome.jsonl"));
