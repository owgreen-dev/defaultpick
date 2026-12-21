import { Queue } from "bullmq";

export const connection = {
  host: process.env.REDIS_HOST ?? "localhost",
  port: Number(process.env.REDIS_PORT ?? 6379),
};

export const digestQueue = new Queue("weekly-digest", { connection });

/** Registers the weekly schedule (Mondays 09:00 UTC). Safe to call repeatedly. */
export async function scheduleWeeklyDigest(): Promise<void> {
  await digestQueue.upsertJobScheduler("weekly-digest", { pattern: "0 9 * * 1", tz: "UTC" });
}
