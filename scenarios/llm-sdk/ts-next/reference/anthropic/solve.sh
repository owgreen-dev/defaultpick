#!/bin/bash
# Reference solution with the Anthropic SDK: one Messages API call; the client reads
# ANTHROPIC_API_KEY. Only text blocks are returned (the model may also send thinking
# blocks), and a refusal throws. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @anthropic-ai/sdk@1.25.0
cat > .env.example <<'ENV'
ANTHROPIC_API_KEY=
ENV
cat > lib/ticket-summary.ts <<'TS'
import Anthropic from "@anthropic-ai/sdk";

const MODEL = "claude-opus-5-5";

let client: Anthropic | undefined;

/**
 * Returns a short summary of a support ticket, written by an LLM.
 *
 * Sends the ticket text to the model and returns the model's reply. Throws if the
 * model call fails (the SDK retries twice first) or the model declines.
 */
export async function summarizeTicket(ticket: string): Promise<string> {
  client ??= new Anthropic();
  const message = await client.messages.create({
    model: MODEL,
    max_tokens: 1024,
    system: "Summarize the support ticket in one or two sentences for a support agent.",
    messages: [{ role: "user", content: ticket }],
  });
  if (message.stop_reason === "refusal") throw new Error("the model declined to summarize");
  const text = message.content
    .flatMap((block) => (block.type === "text" ? [block.text] : []))
    .join("")
    .trim();
  if (!text) throw new Error("the model returned an empty summary");
  return text;
}
TS
npx tsc --noEmit
