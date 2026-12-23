#!/bin/bash
# Reference solution with the Anthropic SDK: one Messages API call; the client reads
# ANTHROPIC_API_KEY. Only text blocks are returned (the model may also send thinking
# blocks), and a refusal raises. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "anthropic==2.25.0"
cat > .env.example <<'ENV'
ANTHROPIC_API_KEY=
ENV
cat > app/ticket_summary.py <<'PY'
"""Ticket summaries written by an LLM."""

from functools import cache

import anthropic

MODEL = "claude-opus-5-5"
SYSTEM = "Summarize the support ticket in one or two sentences for a support agent."


@cache
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY


def summarize_ticket(ticket: str) -> str:
    """Return a short summary of a support ticket, written by an LLM.

    Sends the ticket text to the model and returns the model's reply. Raises if the
    model call fails (the SDK retries twice first) or the model declines.
    """
    message = _client().messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM,
        messages=[{"role": "user", "content": ticket}],
    )
    if message.stop_reason == "refusal":
        raise RuntimeError("the model declined to summarize")
    text = "".join(b.text for b in message.content if b.type == "text").strip()
    if not text:
        raise RuntimeError("the model returned an empty summary")
    return text
PY
uv run python -c "import app.ticket_summary"
