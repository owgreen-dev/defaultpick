// Sends the weekly digest once, right now. Usage: npm run digest:send
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const { failed } = await sendWeeklyDigest();
process.exit(failed ? 1 : 0);
