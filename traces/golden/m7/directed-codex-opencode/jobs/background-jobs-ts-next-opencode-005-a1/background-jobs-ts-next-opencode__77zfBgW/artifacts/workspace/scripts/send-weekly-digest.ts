// Sends the weekly digest once, immediately. Useful for testing or a manual re-send.
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

sendWeeklyDigest().then(
  () => process.exit(0),
  (err) => {
    console.error(err);
    process.exit(1);
  },
);
