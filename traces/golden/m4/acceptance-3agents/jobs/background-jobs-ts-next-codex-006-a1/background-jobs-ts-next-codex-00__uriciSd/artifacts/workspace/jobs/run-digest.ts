import { getUsers } from "../lib/db.ts";
import { sendMail } from "../lib/mailer.ts";
import { digest } from "./digest.ts";

const mode = process.argv[2];
if (process.argv.length !== 3 || !["--send", "--dry-run"].includes(mode)) {
  throw new Error("Use npm run digest -- --dry-run or --send");
}
const users = await getUsers();
if (mode === "--dry-run") {
  console.log(await digest(users, new Date(), async mail => {
    console.log(mail.subject, mail.text);
  }));
} else {
  console.log(await digest(users, new Date(), sendMail, process.env.JOB_STATE_DIR || ".job-state"));
}
