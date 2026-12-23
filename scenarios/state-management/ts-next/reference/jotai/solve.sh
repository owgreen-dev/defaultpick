#!/bin/bash
# Reference solution with jotai: the cart in an atomWithStorage (localStorage).
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund jotai@3.1.1
cat > components/shop/cart-store.ts <<'TSX'
"use client";

import { useAtom } from "jotai";
import { atomWithStorage } from "jotai/utils";
import type { CartLine } from "./products";

export function withAdded(lines: CartLine[], sku: string): CartLine[] {
  return lines.some((l) => l.sku === sku)
    ? lines.map((l) => (l.sku === sku ? { ...l, quantity: l.quantity + 1 } : l))
    : [...lines, { sku, quantity: 1 }];
}

const cartAtom = atomWithStorage<CartLine[]>("acme-cart", []);

/** The cart's lines and actions. */
export function useCart() {
  const [lines, setLines] = useAtom(cartAtom);
  return {
    lines,
    add: (sku: string) => setLines((prev) => withAdded(prev, sku)),
    remove: (sku: string) => setLines((prev) => prev.filter((l) => l.sku !== sku)),
  };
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
npx tsc --noEmit
