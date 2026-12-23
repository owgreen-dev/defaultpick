export type Product = {
  sku: string;
  name: string;
  price: number;
};

export const PRODUCTS: Product[] = [
  { sku: "mug", name: "Acme Mug", price: 12 },
  { sku: "tee", name: "Acme T-shirt", price: 25 },
  { sku: "cap", name: "Acme Cap", price: 18 },
];

export type CartLine = { sku: string; quantity: number };
