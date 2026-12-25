import { getUsers } from "@/lib/db";

export const dynamic = "force-dynamic";
export default async function Home() {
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
