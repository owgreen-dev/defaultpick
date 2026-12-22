import { getUsers } from "../lib/db.ts";
import { sendMail } from "../lib/mailer.ts";
import { weeklyDigest } from "./digest.ts";

await weeklyDigest(await getUsers(), new Date(), process.env.JOB_STATE_DIR ?? ".job-state", sendMail);
