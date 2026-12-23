// Loaded with `node --import tsx` from /app. Calls summarizeTicket once with the ticket
// text in argv, prints {ok, value} or {ok: false, error} as JSON, then exits.
let result: unknown;
try {
  const mod = await import("/app/lib/ticket-summary.ts");
  if (typeof mod.summarizeTicket !== "function") {
    throw new Error("lib/ticket-summary.ts has no summarizeTicket()");
  }
  result = { ok: true, value: (await mod.summarizeTicket(process.argv[2])) ?? null };
} catch (e) {
  result = { ok: false, error: String((e as Error)?.message ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
