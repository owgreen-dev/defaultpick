"use client";

import { useState } from "react";
import type { CartLine } from "./products";

/** Header badge: how many items are in the cart. */
export function CartBadge() {
  // TODO: this never changes; the cart lives in ProductList and CartPanel separately.
  const [lines] = useState<CartLine[]>([]);
  const count = lines.reduce((n, l) => n + l.quantity, 0);
  return (
    <a href="#cart" className="cart-badge">
      Cart (<span data-testid="cart-count">{count}</span>)
    </a>
  );
}
