import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

sendWeeklyDigest().catch((err) => {
  console.error(err);
  process.exit(1);
});
