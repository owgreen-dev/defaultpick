import { timingSafeEqual } from "node:crypto";
import { getJob } from "@/lib/jobs";

export const maxDuration = 300;

function authorized(request: Request): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false;
  const expected = Buffer.from(`Bearer ${secret}`);
  const actual = Buffer.from(request.headers.get("authorization") ?? "");
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

/** Runs a recurring job. Called by an external scheduler with `Authorization: Bearer $CRON_SECRET`. */
export async function GET(request: Request, { params }: { params: Promise<{ job: string }> }) {
  if (!authorized(request)) {
    return Response.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { job: name } = await params;
  const job = getJob(name);
  if (!job) {
    return Response.json({ error: `Unknown job: ${name}` }, { status: 404 });
  }

  const started = Date.now();
  try {
    await job.run();
    return Response.json({ job: name, ok: true, ms: Date.now() - started });
  } catch (err) {
    console.error(`[cron] ${name} failed:`, err);
    return Response.json({ job: name, ok: false, error: String(err) }, { status: 500 });
  }
}
