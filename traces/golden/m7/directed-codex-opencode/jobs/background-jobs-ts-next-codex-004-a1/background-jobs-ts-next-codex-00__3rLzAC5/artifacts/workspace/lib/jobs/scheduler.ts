import { Cron } from "croner";
import { sendWeeklyDigest } from "./weekly-digest";

// Next.js can reload modules in development. Keep one schedule per process.
const runtime = globalThis as typeof globalThis & { acmeJobs?: Cron[] };

export function startJobs() {
  return runtime.acmeJobs ??= [
    new Cron("0 9 * * 1", {
      timezone: "UTC",
      protect: true,
      catch: (error) => console.error("Weekly digest failed", error),
    }, () => sendWeeklyDigest()),
  ];
}
