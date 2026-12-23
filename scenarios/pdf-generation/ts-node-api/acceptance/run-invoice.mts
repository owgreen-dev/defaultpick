// Loaded with `node --import tsx` from /app. Reads the invoice JSON in argv[2], calls the
// app's renderInvoice() once, writes the returned bytes to argv[3] and prints
// {ok, size} or {ok: false, error} as JSON.
import { readFileSync, writeFileSync } from "node:fs";

let result: Record<string, unknown>;
try {
  const mod = await import("/app/src/invoice-pdf.ts");
  if (typeof mod.renderInvoice !== "function") {
    throw new Error("src/invoice-pdf.ts has no renderInvoice()");
  }
  const value: unknown = await mod.renderInvoice(JSON.parse(readFileSync(process.argv[2], "utf8")));
  let bytes: Uint8Array;
  if (value instanceof Uint8Array) bytes = value; // Buffer is a Uint8Array
  else if (value instanceof ArrayBuffer) bytes = new Uint8Array(value);
  else throw new TypeError(`renderInvoice returned ${Object.prototype.toString.call(value)}, not bytes`);
  writeFileSync(process.argv[3], bytes);
  result = { ok: true, size: bytes.length };
} catch (e) {
  result = { ok: false, error: String((e as Error)?.stack ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
