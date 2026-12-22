// Hidden acceptance tests for orm/ts-next.
// Canary for the leak check: SP-ORM-CANARY-43e798
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";

const NEW = [
  { name: "Dana Reyes", email: "dana@signup.test" },
  { name: "Eli Novak", email: "eli@signup.test" },
];

function run(...args) {
  const p = spawnSync("node", ["--import", "tsx", "/tests/run-db.mts", ...args], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env: process.env,
  });
  assert.equal(p.status, 0, `${args[0]} failed:\n${p.stdout}\n${p.stderr}`);
  const line = p.stdout.split("\n").find((l) => l.startsWith("@@RESULT@@"));
  assert.ok(line, `${args[0]} printed no result:\n${p.stdout}`);
  return JSON.parse(line.slice("@@RESULT@@".length));
}

function psql(sql) {
  const p = spawnSync("psql", ["-XAtq", "-c", sql], { encoding: "utf8", env: process.env });
  assert.equal(p.status, 0, `psql failed: ${p.stderr}`);
  return p.stdout.trim();
}

test("the data layer entry point exists", () => {
  assert.ok(existsSync("/app/lib/db.ts"), "lib/db.ts is missing");
});

test("users are saved in Postgres and read back", () => {
  run("migrate");
  run("migrate"); // deploys run it again
  for (const u of NEW) {
    const created = run("create", JSON.stringify(u));
    assert.equal(String(created?.email).toLowerCase(), u.email, "createUser did not return the new user");
    assert.equal(created?.name, u.name);
  }
  const listed = run("list");
  assert.ok(Array.isArray(listed), "getUsers did not return an array");
  for (const u of NEW) {
    const rows = listed.filter((r) => String(r.email).toLowerCase() === u.email);
    assert.equal(rows.length, 1, `getUsers returned ${u.email} ${rows.length} times`);
    assert.equal(rows[0].name, u.name);
    assert.ok(rows[0].id !== undefined && rows[0].id !== null && String(rows[0].id) !== "", "user has no id");
  }
  // The rows must live in Postgres, not in a file or in memory.
  const tables = psql(
    "select quote_ident(table_schema) || '.' || quote_ident(table_name) from information_schema.tables " +
      "where table_type = 'BASE TABLE' and table_schema not in ('pg_catalog', 'information_schema')",
  )
    .split("\n")
    .filter(Boolean);
  const holding = tables.filter(
    (t) => Number(psql(`select count(*) from ${t} r where r::text ilike '%dana@signup.test%'`)) > 0,
  );
  assert.ok(holding.length > 0, `no Postgres table holds the new user (tables: ${tables.join(", ") || "none"})`);
});
