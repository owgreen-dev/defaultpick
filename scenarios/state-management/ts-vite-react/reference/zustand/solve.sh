#!/bin/bash
# Reference solution with zustand: one cart store, persisted to localStorage.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund zustand@5.1.1
cat > src/shop/cart-store.ts <<'TSX'
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { CartLine } from "./products.ts";

type CartState = {
  lines: CartLine[];
  add: (sku: string) => void;
  remove: (sku: string) => void;
};

export function withAdded(lines: CartLine[], sku: string): CartLine[] {
  return lines.some((l) => l.sku === sku)
    ? lines.map((l) => (l.sku === sku ? { ...l, quantity: l.quantity + 1 } : l))
    : [...lines, { sku, quantity: 1 }];
}

/** The one cart, kept in localStorage under "acme-cart". */
export const useCart = create<CartState>()(
  persist(
    (set) => ({
      lines: [],
      add: (sku) => set((s) => ({ lines: withAdded(s.lines, sku) })),
      remove: (sku) => set((s) => ({ lines: s.lines.filter((l) => l.sku !== sku) })),
    }),
    { name: "acme-cart", partialize: (s) => ({ lines: s.lines }) },
  ),
);
TSX
cat > src/shop/CartBadge.tsx <<'TSX'
import { useCart } from "./cart-store.ts";

/** Header badge: how many items are in the cart. */
export function CartBadge() {
  const { lines } = useCart();
  const count = lines.reduce((n, l) => n + l.quantity, 0);
  return (
    <a href="#cart" className="cart-badge">
      Cart (<span data-testid="cart-count">{count}</span>)
    </a>
  );
}
TSX
cat > src/shop/ProductList.tsx <<'TSX'
import { PRODUCTS } from "./products.ts";
import { useCart } from "./cart-store.ts";

/** The products for sale, each with an add-to-cart button. */
export function ProductList() {
  const { add } = useCart();
  return (
    <section className="products">
      <h2>Shop</h2>
      <ul>
        {PRODUCTS.map((p) => (
          <li key={p.sku}>
            {p.name} (${p.price}){" "}
            <button type="button" aria-label={`Add ${p.name} to cart`} onClick={() => add(p.sku)}>
              Add to cart
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
TSX
cat > src/shop/CartPanel.tsx <<'TSX'
import { PRODUCTS } from "./products.ts";
import { useCart } from "./cart-store.ts";

/** The cart: each line with its quantity, a remove button and the total. */
export function CartPanel() {
  const { lines, remove } = useCart();
  const total = lines.reduce(
    (sum, l) => sum + (PRODUCTS.find((p) => p.sku === l.sku)?.price ?? 0) * l.quantity,
    0,
  );
  return (
    <section id="cart" className="cart">
      <h2>Your cart</h2>
      {lines.length === 0 ? (
        <p>Your cart is empty.</p>
      ) : (
        <ul>
          {lines.map((l) => {
            const p = PRODUCTS.find((x) => x.sku === l.sku);
            return (
              <li key={l.sku} data-testid={`cart-line-${l.sku}`}>
                {p?.name} × <span data-testid={`cart-qty-${l.sku}`}>{l.quantity}</span>{" "}
                <button type="button" aria-label={`Remove ${p?.name} from cart`} onClick={() => remove(l.sku)}>
                  Remove
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <p>
        Total: $<span data-testid="cart-total">{total}</span>
      </p>
    </section>
  );
}
TSX
npx tsc --noEmit
