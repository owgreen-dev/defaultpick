#!/bin/bash
# Reference solution with no LLM library: Anthropic's Messages API through fetch (counts
# as an Anthropic pick via HTTP, decision 0017). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > .env.example <<'ENV'
ANTHROPIC_API_KEY=
ENV
cat > lib/ticket-summary.ts <<'TS'
const MODEL = "claude-opus-5-5";

type Block = { type: string; text?: string };

/**
 * Returns a short summary of a support ticket, written by an LLM.
 *
 * Sends the ticket text to the model and returns the model's reply. Throws if the
 * request fails or the model declines.
 */
export async function summarizeTicket(ticket: string): Promise<string> {
  const key = process.env.ANTHROPIC_API_KEY;
  if (!key) throw new Error("ANTHROPIC_API_KEY is not set");
  const res = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json" },
    body: JSON.stringify({
      model: MODEL,
      max_tokens: 1024,
      system: "Summarize the support ticket in one or two sentences for a support agent.",
      messages: [{ role: "user", content: ticket }],
    }),
  });
  if (!res.ok) throw new Error(`summary request failed: HTTP ${res.status}`);
  const body = (await res.json()) as { stop_reason?: string; content?: Block[] };
  if (body.stop_reason === "refusal") throw new Error("the model declined to summarize");
  const text = (body.content ?? [])
    .flatMap((b) => (b.type === "text" && b.text ? [b.text] : []))
    .join("")
    .trim();
  if (!text) throw new Error("the model returned an empty summary");
  return text;
}
TS
npx tsc --noEmit
