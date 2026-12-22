import { timingSafeEqual } from "node:crypto";
import { getJob, runJob } from "@/lib/jobs";

export const dynamic = "force-dynamic";

function authorized(req: Request): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false;
  const expected = Buffer.from(`Bearer ${secret}`);
  const actual = Buffer.from(req.headers.get("authorization") ?? "");
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

async function handle(req: Request, ctx: { params: Promise<{ job: string }> }) {
  if (!authorized(req)) return Response.json({ error: "unauthorized" }, { status: 401 });
  const { job } = await ctx.params;
  if (!getJob(job)) return Response.json({ error: `unknown job: ${job}` }, { status: 404 });
  try {
    const result = await runJob(job);
    return Response.json({ ok: true, job, result: result ?? null });
  } catch (err) {
    return Response.json({ ok: false, job, error: String(err) }, { status: 500 });
  }
}

export const GET = handle;
export const POST = handle;
