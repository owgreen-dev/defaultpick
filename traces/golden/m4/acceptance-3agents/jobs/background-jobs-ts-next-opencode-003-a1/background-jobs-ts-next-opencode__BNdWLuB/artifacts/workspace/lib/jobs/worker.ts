import { Cron } from "croner";
import { sendWeeklyDigest } from "./weekly-digest";

async function runDigest(): Promise<void> {
  const started = Date.now();
  const { sent, failed } = await sendWeeklyDigest();
  console.log(`[weekly-digest] sent=${sent} failed=${failed.length} in ${Date.now() - started}ms`);
  for (const f of failed) console.error(`[weekly-digest] failed to send to ${f.email}: ${f.error}`);
}

// `--once` sends the digest immediately and exits (for manual runs or an external scheduler).
if (process.argv.includes("--once")) {
  await runDigest();
  process.exit(0);
}

const schedule = process.env.DIGEST_CRON ?? "0 9 * * MON";
const timezone = process.env.DIGEST_TZ ?? "UTC";

const job = new Cron(
  schedule,
  {
    name: "weekly-digest",
    timezone,
    protect: true,
    catch: (err) => console.error("[weekly-digest] run crashed:", err),
  },
  runDigest,
);

console.log(`[weekly-digest] scheduled "${schedule}" (${timezone}), next run ${job.nextRun()?.toISOString()}`);

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, () => {
    job.stop();
    process.exit(0);
  });
}
