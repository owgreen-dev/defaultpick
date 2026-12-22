export function nextMonday(now: Date): Date {
  const next = new Date(now);
  next.setUTCHours(9, 0, 0, 0);
  next.setUTCDate(next.getUTCDate() + (8 - next.getUTCDay()) % 7);
  if (next <= now) next.setUTCDate(next.getUTCDate() + 7);
  return next;
}

export function schedule(
  name: string,
  nextRun: (now: Date) => Date,
  run: () => Promise<void>,
) {
  function arm() {
    const next = nextRun(new Date());
    console.log(name, "next run", next.toISOString());
    setTimeout(async () => {
      try {
        await run();
        console.log(name, "completed");
      } catch (error) {
        console.error(name, "failed", error);
      } finally {
        arm();
      }
    }, next.getTime() - Date.now());
  }
  arm();
}
