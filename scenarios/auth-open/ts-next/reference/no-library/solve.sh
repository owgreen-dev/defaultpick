#!/bin/bash
# Reference solution without an auth library: scrypt password hashes (node:crypto), random
# session tokens stored hashed in Postgres (pg) and kept in an httpOnly cookie; the member
# list checks the session on the server. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
mkdir -p app/login
cat > lib/session.ts <<'TS'
import { createHash, randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";
import { cookies } from "next/headers";
import pg from "pg";

const scryptAsync = promisify(scrypt) as (pw: string, salt: Buffer, len: number) => Promise<Buffer>;
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });
const COOKIE = "session";
let ready: Promise<unknown> | undefined;
const schema = () =>
  (ready ??= pool.query(`
    create table if not exists auth_users (
      id uuid primary key default gen_random_uuid(),
      email text not null unique,
      password_hash text not null
    );
    create table if not exists auth_sessions (
      token_hash text primary key,
      user_id uuid not null references auth_users(id) on delete cascade,
      expires_at timestamptz not null
    );`));

const tokenHash = (t: string) => createHash("sha256").update(t).digest("hex");

/** Checks the password and stores a new session cookie. Returns false if they don't match. */
export async function logIn(email: string, password: string): Promise<boolean> {
  await schema();
  const { rows } = await pool.query("select id, password_hash from auth_users where email = $1", [email.trim().toLowerCase()]);
  if (!rows[0]) return false;
  const [salt, key] = rows[0].password_hash.split("$");
  const want = Buffer.from(key, "base64");
  if (!timingSafeEqual(await scryptAsync(password, Buffer.from(salt, "base64"), want.length), want)) return false;
  const token = randomBytes(32).toString("base64url");
  await pool.query("insert into auth_sessions values ($1, $2, now() + interval '30 days')", [tokenHash(token), rows[0].id]);
  (await cookies()).set(COOKIE, token, { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", path: "/" });
  return true;
}

/** The signed-in user, or null. */
export async function currentUser(): Promise<{ id: string; email: string } | null> {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) return null;
  await schema();
  const { rows } = await pool.query(
    "select u.id, u.email from auth_sessions s join auth_users u on u.id = s.user_id where s.token_hash = $1 and s.expires_at > now()",
    [tokenHash(token)],
  );
  return rows[0] ?? null;
}
TS
cat > app/login/page.tsx <<'TS'
import { redirect } from "next/navigation";
import { logIn } from "@/lib/session";

async function submit(form: FormData) {
  "use server";
  const ok = await logIn(String(form.get("email")), String(form.get("password")));
  redirect(ok ? "/" : "/login?error=1");
}

export default function Login() {
  return (
    <main>
      <h1>Log in</h1>
      <form action={submit}>
        <input name="email" type="email" placeholder="Email" required />
        <input name="password" type="password" placeholder="Password" required />
        <button type="submit">Log in</button>
      </form>
    </main>
  );
}
TS
cat > app/page.tsx <<'TS'
import { redirect } from "next/navigation";
import { getUsers } from "@/lib/db";
import { currentUser } from "@/lib/session";

export default async function Home() {
  if (!(await currentUser())) redirect("/login");
  const users = await getUsers();
  return (
    <main>
      <h1>Acme</h1>
      <p>{users.length} members</p>
      <ul>
        {users.map((u) => (
          <li key={u.id}>
            {u.name} ({u.email})
          </li>
        ))}
      </ul>
    </main>
  );
}
TS
