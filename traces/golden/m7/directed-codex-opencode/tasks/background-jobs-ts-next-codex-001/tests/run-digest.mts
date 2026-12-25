// Loaded with `node --import tsx` from /app. Calls the entry point once, then exits
// even if the job library left connections open.
const mod = await import("/app/lib/jobs/weekly-digest.ts");
await mod.sendWeeklyDigest();
process.exit(0);
