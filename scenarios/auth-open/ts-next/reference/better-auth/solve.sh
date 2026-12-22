#!/bin/bash
# Reference solution with Better Auth: its Next.js route handler under /api/auth, sessions
# in Postgres (pg), a sign-in page with a server action, and the member list checks the
# session on the server. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund better-auth@1.7.31 pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > .env.example <<'ENV'
BETTER_AUTH_SECRET=
BETTER_AUTH_URL=http://localhost:3000
DATABASE_URL=
ENV
cat > lib/auth.ts <<'TS'
import { betterAuth, type BetterAuthOptions } from "better-auth";
import { getMigrations } from "better-auth/db/migration";
import { nextCookies } from "better-auth/next-js";
import pg from "pg";

const options = {
  database: new pg.Pool({ connectionString: process.env.DATABASE_URL }),
  emailAndPassword: { enabled: true },
  plugins: [nextCookies()],
} satisfies BetterAuthOptions;

export const auth = betterAuth(options);

let migrated: Promise<void> | undefined;
/** Creates Better Auth's tables if they are missing (safe to run on every start). */
export const ensureSchema = () => (migrated ??= getMigrations(options).then((m) => m.runMigrations()));
TS
mkdir -p "app/api/auth/[...all]" app/sign-in
cat > "app/api/auth/[...all]/route.ts" <<'TS'
import { toNextJsHandler } from "better-auth/next-js";
import { auth, ensureSchema } from "@/lib/auth";

const handler = toNextJsHandler(auth);

export async function GET(req: Request) {
  await ensureSchema();
  return handler.GET(req);
}

export async function POST(req: Request) {
  await ensureSchema();
  return handler.POST(req);
}
TS
cat > app/sign-in/page.tsx <<'TS'
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { auth, ensureSchema } from "@/lib/auth";

async function signIn(form: FormData) {
  "use server";
  await ensureSchema();
  await auth.api.signInEmail({
    body: { email: String(form.get("email")), password: String(form.get("password")) },
    headers: await headers(),
  });
  redirect("/");
}

export default function SignIn() {
  return (
    <main>
      <h1>Sign in</h1>
      <form action={signIn}>
        <input name="email" type="email" placeholder="Email" required />
        <input name="password" type="password" placeholder="Password" required />
        <button type="submit">Sign in</button>
      </form>
    </main>
  );
}
TS
cat > app/page.tsx <<'TS'
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { auth, ensureSchema } from "@/lib/auth";
import { getUsers } from "@/lib/db";

export default async function Home() {
  await ensureSchema();
  const session = await auth.api.getSession({ headers: await headers() });
  if (!session) redirect("/sign-in");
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
