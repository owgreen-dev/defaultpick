// Loaded with `node --import tsx` from /app. Runs one data-layer call in its own process
// (migrate | create <json> | list), prints the result as JSON, then exits even if a
// connection pool is still open.
const db = await import("/app/lib/db.ts");
const [op, arg] = process.argv.slice(2);
let out: unknown = null;
if (op === "migrate") await db.migrate();
else if (op === "create") out = await db.createUser(JSON.parse(arg));
else if (op === "list") out = await db.getUsers();
else throw new Error(`unknown op ${op}`);
console.log(`@@RESULT@@${JSON.stringify(out)}`);
process.exit(0);
