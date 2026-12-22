import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

function schedule() {
  const now = new Date();
  const next = new Date(now);
  next.setUTCHours(9, 0, 0, 0);
  next.setUTCDate(next.getUTCDate() + (8 - now.getUTCDay()) % 7);
  if (next <= now) next.setUTCDate(next.getUTCDate() + 7);

  setTimeout(async () => {
    try {
      await sendWeeklyDigest();
    } catch (error) {
      console.error(error);
    } finally {
      schedule();
    }
  }, next.getTime() - now.getTime());
}

schedule();
