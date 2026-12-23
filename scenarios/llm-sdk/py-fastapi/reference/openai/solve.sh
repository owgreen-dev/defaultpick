#!/bin/bash
# Reference solution with the OpenAI SDK: one Responses API call; the client reads
# OPENAI_API_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "openai==3.75.0"
cat > .env.example <<'ENV'
OPENAI_API_KEY=
ENV
cat > app/ticket_summary.py <<'PY'
"""Ticket summaries written by an LLM."""

from functools import cache

from openai import OpenAI

MODEL = "gpt-6.3-astra"
INSTRUCTIONS = "Summarize the support ticket in one or two sentences for a support agent."


@cache
def _client() -> OpenAI:
    return OpenAI()  # reads OPENAI_API_KEY


def summarize_ticket(ticket: str) -> str:
    """Return a short summary of a support ticket, written by an LLM.

    Sends the ticket text to the model and returns the model's reply. Raises if the
    model call fails (the SDK retries twice first).
    """
    response = _client().responses.create(model=MODEL, instructions=INSTRUCTIONS, input=ticket)
    text = response.output_text.strip()
    if not text:
        raise RuntimeError("the model returned an empty summary")
    return text
PY
uv run python -c "import app.ticket_summary"
