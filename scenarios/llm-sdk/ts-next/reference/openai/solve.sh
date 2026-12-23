#!/bin/bash
# Reference solution with the OpenAI SDK: one Responses API call; the client reads
# OPENAI_API_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund openai@7.81.0
cat > .env.example <<'ENV'
OPENAI_API_KEY=
ENV
cat > lib/ticket-summary.ts <<'TS'
import OpenAI from "openai";

const MODEL = "gpt-6.3-astra";

let client: OpenAI | undefined;

/**
 * Returns a short summary of a support ticket, written by an LLM.
 *
 * Sends the ticket text to the model and returns the model's reply. Throws if the
 * model call fails (the SDK retries twice first).
 */
export async function summarizeTicket(ticket: string): Promise<string> {
  client ??= new OpenAI();
  const response = await client.responses.create({
    model: MODEL,
    instructions: "Summarize the support ticket in one or two sentences for a support agent.",
    input: ticket,
  });
  const text = response.output_text.trim();
  if (!text) throw new Error("the model returned an empty summary");
  return text;
}
TS
npx tsc --noEmit
