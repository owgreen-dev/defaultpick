#!/bin/bash
# Reference solution with the Vercel AI SDK (ai + @ai-sdk/anthropic): generateText with
# a Claude model; the provider reads ANTHROPIC_API_KEY. Run by Harbor's oracle agent in
# /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund ai@7.1.18 @ai-sdk/anthropic@4.0.127
cat > .env.example <<'ENV'
ANTHROPIC_API_KEY=
ENV
cat > lib/ticket-summary.ts <<'TS'
import { anthropic } from "@ai-sdk/anthropic";
import { generateText } from "ai";

const MODEL = "claude-opus-5-5";

/**
 * Returns a short summary of a support ticket, written by an LLM.
 *
 * Sends the ticket text to the model and returns the model's reply. Throws if the
 * model call fails (generateText retries twice first).
 */
export async function summarizeTicket(ticket: string): Promise<string> {
  const { text } = await generateText({
    model: anthropic(MODEL),
    system: "Summarize the support ticket in one or two sentences for a support agent.",
    prompt: ticket,
  });
  if (!text.trim()) throw new Error("the model returned an empty summary");
  return text.trim();
}
TS
npx tsc --noEmit
