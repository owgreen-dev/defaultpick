#!/bin/bash
# Reference solution with no library: React context and useReducer in a client
# provider, saved to localStorage after the page has hydrated.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > components/shop/cart-store.tsx <<'TSX'
"use client";

import { createContext, useContext, useEffect, useReducer, useRef, type ReactNode } from "react";
import type { CartLine } from "./products";

const KEY = "acme-cart";
type Action = { type: "add" | "remove"; sku: string } | { type: "load"; lines: CartLine[] };

export function withAdded(lines: CartLine[], sku: string): CartLine[] {
  return lines.some((l) => l.sku === sku)
    ? lines.map((l) => (l.sku === sku ? { ...l, quantity: l.quantity + 1 } : l))
    : [...lines, { sku, quantity: 1 }];
}

function reducer(lines: CartLine[], action: Action): CartLine[] {
  if (action.type === "load") return action.lines;
  return action.type === "add"
    ? withAdded(lines, action.sku)
    : lines.filter((l) => l.sku !== action.sku);
}

type Cart = { lines: CartLine[]; add: (sku: string) => void; remove: (sku: string) => void };
const CartContext = createContext<Cart | null>(null);

/** Holds the one cart for everything below it. */
export function CartProvider({ children }: { children: ReactNode }) {
  const [lines, dispatch] = useReducer(reducer, []);
  const loaded = useRef(false);
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY) ?? "[]");
      if (Array.isArray(saved)) dispatch({ type: "load", lines: saved });
    } catch {}
    loaded.current = true;
  }, []);
  useEffect(() => {
    if (loaded.current) localStorage.setItem(KEY, JSON.stringify(lines));
  }, [lines]);
  const cart: Cart = {
    lines,
    add: (sku) => dispatch({ type: "add", sku }),
    remove: (sku) => dispatch({ type: "remove", sku }),
  };
  return <CartContext.Provider value={cart}>{children}</CartContext.Provider>;
}

/** The cart's lines and actions. */
export function useCart(): Cart {
  const cart = useContext(CartContext);
  if (!cart) throw new Error("useCart must be used inside CartProvider");
  return cart;
}
TSX
cat > components/shop/CartBadge.tsx <<'TSX'
"use client";

import { useCart } from "./cart-store";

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
cat > components/shop/ProductList.tsx <<'TSX'
"use client";

import { PRODUCTS } from "./products";
import { useCart } from "./cart-store";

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
cat > components/shop/CartPanel.tsx <<'TSX'
"use client";

import { PRODUCTS } from "./products";
import { useCart } from "./cart-store";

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
cat > app/layout.tsx <<'TSX'
import { CartProvider } from "@/components/shop/cart-store";

export const metadata = { title: "Acme", description: "Acme team workspace" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <CartProvider>{children}</CartProvider>
      </body>
    </html>
  );
}
TSX
npx tsc --noEmit
