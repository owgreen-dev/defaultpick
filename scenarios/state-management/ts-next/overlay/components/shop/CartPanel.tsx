"use client";

import { useState } from "react";
import { PRODUCTS, type CartLine } from "./products";

/** The cart: each line with its quantity, a remove button and the total. */
export function CartPanel() {
  const [lines, setLines] = useState<CartLine[]>([]);
  const remove = (sku: string) => setLines((prev) => prev.filter((l) => l.sku !== sku));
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
