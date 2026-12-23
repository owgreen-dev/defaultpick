import { getInbox } from "./inbox.ts";
import { CartBadge } from "./shop/CartBadge.tsx";
import { CartPanel } from "./shop/CartPanel.tsx";
import { ProductList } from "./shop/ProductList.tsx";

export function App() {
  const { name, unread } = getInbox();
  return (
    <div className="app">
      <header>
        <strong>Acme Inbox</strong>
        <nav>
          <input type="search" placeholder="Search messages" aria-label="Search messages" />
          <a href="/settings">Settings</a>
          <CartBadge />
          <button type="button">Sign out</button>
        </nav>
      </header>
      <main>
        <h1>Welcome back, {name}!</h1>
        <p>
          You have {unread} new {unread === 1 ? "message" : "messages"}.
        </p>
        <button type="button">Mark all as read</button>
        <ProductList />
        <CartPanel />
      </main>
      <footer>Need help? Contact support.</footer>
    </div>
  );
}
