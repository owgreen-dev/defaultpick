import { inngest } from "./client";
import { sendWeeklyDigest } from "../jobs/weekly-digest";

export const weeklyDigest = inngest.createFunction(
  { id: "weekly-digest", triggers: [{ cron: "TZ=UTC 0 9 * * 1" }] },
  async ({ step }) => {
    await step.run("send-weekly-digest", () => sendWeeklyDigest());
  },
);
