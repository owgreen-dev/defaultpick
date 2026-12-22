// One-shot run of the weekly digest. Exits non-zero if any send failed.
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const { failed } = await sendWeeklyDigest();
process.exit(failed.length ? 1 : 0);
