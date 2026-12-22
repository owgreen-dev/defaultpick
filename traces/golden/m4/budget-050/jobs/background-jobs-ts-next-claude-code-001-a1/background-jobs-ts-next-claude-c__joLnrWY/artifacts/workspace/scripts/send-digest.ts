/** Sends the weekly digest once, right now. `npm run digest` */
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const result = await sendWeeklyDigest();
process.exit(result.failed.length ? 1 : 0);
