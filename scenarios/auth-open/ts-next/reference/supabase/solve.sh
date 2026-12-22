#!/bin/bash
# Reference solution with Supabase Auth through @supabase/ssr: a server client that keeps
# the session in cookies, a login page with a server action, and the member list checks the
# user on the server. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @supabase/supabase-js@2.121.0 @supabase/ssr@0.12.7
cat > .env.example <<'ENV'
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
ENV
mkdir -p lib/supabase app/login
cat > lib/supabase/server.ts <<'TS'
import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";

/** A Supabase client for server components and actions, with the session in cookies. */
export async function createClient() {
  const cookieStore = await cookies();
  return createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!, {
    cookies: {
      getAll: () => cookieStore.getAll(),
      setAll: (list) => {
        try {
          for (const { name, value, options } of list) cookieStore.set(name, value, options);
        } catch {
          // Server components can't set cookies; the next action or route refreshes them.
        }
      },
    },
  });
}
TS
cat > app/login/page.tsx <<'TS'
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

async function logIn(form: FormData) {
  "use server";
  const supabase = await createClient();
  const { error } = await supabase.auth.signInWithPassword({
    email: String(form.get("email")),
    password: String(form.get("password")),
  });
  redirect(error ? "/login?error=1" : "/");
}

export default function Login() {
  return (
    <main>
      <h1>Log in</h1>
      <form action={logIn}>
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
import { createClient } from "@/lib/supabase/server";

export default async function Home() {
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  if (!data.user) redirect("/login");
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
