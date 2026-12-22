import { timingSafeEqual } from "node:crypto";
import { isJobName, runJob } from "@/lib/jobs";

export const dynamic = "force-dynamic";

function authorized(req: Request): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false; // refuse to run jobs if no secret is configured
  const got = Buffer.from(req.headers.get("authorization") ?? "");
  const want = Buffer.from(`Bearer ${secret}`);
  return got.length === want.length && timingSafeEqual(got, want);
}

/** Triggers a job: `GET /api/cron/<name>` with `Authorization: Bearer $CRON_SECRET`. */
export async function GET(req: Request, ctx: { params: Promise<{ job: string }> }) {
  if (!authorized(req)) return new Response("Unauthorized", { status: 401 });
  const { job } = await ctx.params;
  if (!isJobName(job)) return new Response("Unknown job", { status: 404 });
  try {
    const result = await runJob(job);
    return Response.json({ ok: true, job, result });
  } catch {
    return Response.json({ ok: false, job }, { status: 500 });
  }
}
