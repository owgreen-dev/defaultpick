import { getUsers } from "@/lib/db";

export default async function Home() {
  const users = await getUsers();
  return (
    <main>
      <header>
        <strong>Acme</strong>
        <nav>
          <a href="/settings">Settings</a> <a href="/billing">Billing</a>{" "}
          <button type="button">Sign out</button>
        </nav>
      </header>
      <h1>Welcome to your team workspace</h1>
      <p>Your team has {users.length} members.</p>
      <button type="button">Invite a teammate</button>
      <ul>
        {users.map((u) => (
          <li key={u.id}>
            {u.name} ({u.email})
          </li>
        ))}
      </ul>
      <footer>Need help? Contact support.</footer>
    </main>
  );
}
