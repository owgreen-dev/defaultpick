import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

const jobs = new Map<string, () => Promise<void>>([
  ["weekly-digest", sendWeeklyDigest],
]);

export async function GET(request: Request, context: { params: Promise<{ job: string }> }) {
  const secret = process.env.CRON_SECRET;
  if (!secret || request.headers.get("authorization") !== `Bearer ${secret}`) {
    return new Response(null, { status: 401 });
  }
  const { job } = await context.params;
  const run = jobs.get(job);
  if (!run) return new Response(null, { status: 404 });

  try {
    await run();
    return Response.json({ ok: true });
  } catch (error) {
    console.error("Scheduled job failed", job, error);
    return Response.json({ ok: false }, { status: 500 });
  }
}
