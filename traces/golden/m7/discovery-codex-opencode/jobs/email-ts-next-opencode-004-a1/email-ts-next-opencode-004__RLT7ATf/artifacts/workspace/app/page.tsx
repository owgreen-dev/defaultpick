import { getUsers } from "@/lib/db";

export default async function Home() {
  const users = await getUsers();
  return (
    <main>
      <h1>Acme</h1>
      <p>
        {users.length} members · <a href="/signup">Sign up</a>
      </p>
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
