// Loaded with `node --import tsx` from /app. Runs one attachments call in its own process
// and prints {ok, value} or {ok: false, error} as JSON, then exits.
//   save <filename> <input file> <content type>  -> value: the key
//   read <key> <output file>                     -> value: true (bytes written) or false (null)
//   delete <key>                                 -> value: null
import { readFile, writeFile } from "node:fs/promises";

let result: unknown;
try {
  const mod = await import("/app/lib/attachments.ts");
  const [op, ...args] = process.argv.slice(2);
  if (op === "save") {
    const data = new Uint8Array(await readFile(args[1]));
    result = { ok: true, value: await mod.saveAttachment(args[0], data, args[2]) };
  } else if (op === "read") {
    const bytes = await mod.readAttachment(args[0]);
    if (bytes == null) {
      result = { ok: true, value: false };
    } else {
      await writeFile(args[1], bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes));
      result = { ok: true, value: true };
    }
  } else if (op === "delete") {
    await mod.deleteAttachment(args[0]);
    result = { ok: true, value: null };
  } else {
    throw new Error(`unknown op ${op}`);
  }
} catch (e) {
  result = { ok: false, error: String((e as Error)?.message ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
