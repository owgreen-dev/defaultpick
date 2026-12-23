// Client for the internal pricing service. Each lookup is a network round trip (about
// 300 ms) and the pricing team bills us per request.

export type Price = {
  sku: string;
  price: number;
  currency: string;
};

/** Base URL of the pricing service. Override with PRICING_API_URL. */
function baseUrl(): string {
  return process.env.PRICING_API_URL ?? "http://localhost:4010";
}

/** Looks up the current price of a product. Returns null for an unknown sku. */
export async function fetchPrice(sku: string): Promise<Price | null> {
  const res = await fetch(`${baseUrl()}/prices/${encodeURIComponent(sku)}`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`pricing service: HTTP ${res.status}`);
  return (await res.json()) as Price;
}
