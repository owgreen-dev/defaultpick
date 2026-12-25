/** Sends the weekly digest once and exits. Use it for manual runs and testing. */
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const { failed } = await sendWeeklyDigest();
process.exit(failed > 0 ? 1 : 0);
