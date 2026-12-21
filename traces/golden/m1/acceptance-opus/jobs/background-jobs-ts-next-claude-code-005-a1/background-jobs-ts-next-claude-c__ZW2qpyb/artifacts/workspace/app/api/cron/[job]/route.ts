import { getJob, runJob } from "@/lib/jobs";

export const dynamic = "force-dynamic";

/**
 * Trigger a recurring job from an external scheduler (Vercel Cron, GitHub
 * Actions, crontab + curl, ...). Requires `Authorization: Bearer $CRON_SECRET`.
 */
export async function GET(req: Request, ctx: { params: Promise<{ job: string }> }) {
  const secret = process.env.CRON_SECRET;
  if (!secret) return Response.json({ error: "CRON_SECRET is not configured" }, { status: 500 });
  if (req.headers.get("authorization") !== `Bearer ${secret}`) {
    return Response.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { job } = await ctx.params;
  if (!getJob(job)) return Response.json({ error: `Unknown job: ${job}` }, { status: 404 });

  try {
    const result = await runJob(job);
    return Response.json({ ok: true, job, result: result ?? null });
  } catch {
    return Response.json({ ok: false, job }, { status: 500 });
  }
}
