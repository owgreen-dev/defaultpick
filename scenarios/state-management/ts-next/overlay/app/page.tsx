import { getUsers } from "@/lib/db";
import { CartBadge } from "@/components/shop/CartBadge";
import { CartPanel } from "@/components/shop/CartPanel";
import { ProductList } from "@/components/shop/ProductList";

export default async function Home() {
  const users = await getUsers();
  return (
    <main>
      <header>
        <h1>Acme</h1>
        <CartBadge />
      </header>
      <p>{users.length} members</p>
      <ul>
        {users.map((u) => (
          <li key={u.id}>
            {u.name} ({u.email})
          </li>
        ))}
      </ul>
      <ProductList />
      <CartPanel />
    </main>
  );
}
