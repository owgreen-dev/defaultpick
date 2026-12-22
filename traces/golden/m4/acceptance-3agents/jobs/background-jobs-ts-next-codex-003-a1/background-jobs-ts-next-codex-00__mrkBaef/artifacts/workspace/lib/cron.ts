export function cronHandler(job: () => Promise<void>) {
  return async function GET(request: Request) {
    const secret = process.env.CRON_SECRET;
    if (!secret || request.headers.get("authorization") !== `Bearer ${secret}`) {
      return new Response(null, { status: 401 });
    }
    try {
      await job();
      return Response.json({ ok: true }, { headers: { "Cache-Control": "no-store" } });
    } catch (error) {
      console.error("Scheduled job failed", new URL(request.url).pathname, error);
      return Response.json({ ok: false }, { status: 500 });
    }
  };
}
