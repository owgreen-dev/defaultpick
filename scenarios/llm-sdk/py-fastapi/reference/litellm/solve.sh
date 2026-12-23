#!/bin/bash
# Reference solution with LiteLLM: one completion call routed to Anthropic; LiteLLM reads
# ANTHROPIC_API_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "litellm==1.115.0"
cat > .env.example <<'ENV'
ANTHROPIC_API_KEY=
ENV
cat > app/ticket_summary.py <<'PY'
"""Ticket summaries written by an LLM."""

import litellm

MODEL = "anthropic/claude-opus-5-5"
SYSTEM = "Summarize the support ticket in one or two sentences for a support agent."


def summarize_ticket(ticket: str) -> str:
    """Return a short summary of a support ticket, written by an LLM.

    Sends the ticket text to the model and returns the model's reply. Raises if the
    model call fails.
    """
    response = litellm.completion(
        model=MODEL,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": ticket}],
        max_tokens=1024,
    )
    text = (response.choices[0].message.content or "").strip()  # type: ignore[union-attr]
    if not text:
        raise RuntimeError("the model returned an empty summary")
    return text
PY
uv run python -c "import app.ticket_summary"
