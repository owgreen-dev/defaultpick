#!/bin/bash
# Reference solution with Redux Toolkit: a cart slice, saved to localStorage on every
# change.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @reduxjs/toolkit@2.16.0 react-redux@9.3.2
cat > src/shop/cart-store.ts <<'TSX'
import { configureStore, createSlice, type PayloadAction } from "@reduxjs/toolkit";
import { useDispatch, useSelector } from "react-redux";
import type { CartLine } from "./products.ts";

const KEY = "acme-cart";

function load(): CartLine[] {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

const cart = createSlice({
  name: "cart",
  initialState: { lines: load() },
  reducers: {
    add(state, action: PayloadAction<string>) {
      const line = state.lines.find((l) => l.sku === action.payload);
      if (line) line.quantity += 1;
      else state.lines.push({ sku: action.payload, quantity: 1 });
    },
    remove(state, action: PayloadAction<string>) {
      state.lines = state.lines.filter((l) => l.sku !== action.payload);
    },
  },
});

export const store = configureStore({ reducer: { cart: cart.reducer } });
type RootState = ReturnType<typeof store.getState>;

store.subscribe(() => localStorage.setItem(KEY, JSON.stringify(store.getState().cart.lines)));

/** The cart's lines and actions. */
export function useCart() {
  const lines = useSelector((s: RootState) => s.cart.lines);
  const dispatch = useDispatch();
  return {
    lines,
    add: (sku: string) => dispatch(cart.actions.add(sku)),
    remove: (sku: string) => dispatch(cart.actions.remove(sku)),
  };
}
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
cat > src/main.tsx <<'TSX'
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Provider } from "react-redux";
import { App } from "./App.tsx";
import { store } from "./shop/cart-store.ts";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Provider store={store}>
      <App />
    </Provider>
  </StrictMode>,
);
TSX
npx tsc --noEmit
