"use client";

import { useState } from "react";
import { PRODUCTS, type CartLine } from "./products";

/** The products for sale, each with an add-to-cart button. */
export function ProductList() {
  const [lines, setLines] = useState<CartLine[]>([]);

  function add(sku: string) {
    setLines((prev) => {
      const line = prev.find((l) => l.sku === sku);
      return line
        ? prev.map((l) => (l.sku === sku ? { ...l, quantity: l.quantity + 1 } : l))
        : [...prev, { sku, quantity: 1 }];
    });
  }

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
      <p className="muted">{lines.length} products picked</p>
    </section>
  );
}
