import { cronHandler } from "@/lib/cron";
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

// Next.js otherwise forwards HEAD requests to GET.
export function HEAD() {
  return new Response(null, { status: 405 });
}

export const GET = cronHandler(sendWeeklyDigest);
