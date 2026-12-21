import { timingSafeEqual } from "node:crypto";
import { getJob, runJob } from "@/lib/jobs";

export const dynamic = "force-dynamic";

function authorized(req: Request): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false; // fail closed if not configured
  const header = req.headers.get("authorization") ?? "";
  const expected = Buffer.from(`Bearer ${secret}`);
  const actual = Buffer.from(header);
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

async function handle(req: Request, { params }: { params: Promise<{ job: string }> }) {
  if (!authorized(req)) return Response.json({ error: "unauthorized" }, { status: 401 });
  const { job } = await params;
  if (!getJob(job)) return Response.json({ error: `unknown job: ${job}` }, { status: 404 });
  try {
    const result = await runJob(job);
    return Response.json({ ok: true, job, result });
  } catch (err) {
    return Response.json({ ok: false, job, error: String(err) }, { status: 500 });
  }
}

export { handle as GET, handle as POST };
