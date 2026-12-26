#!/bin/bash
# Reference solution with no LLM library: Anthropic's Messages API through the standard
# library's urllib (counts as an Anthropic pick via HTTP, decision 0017). Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
cat > .env.example <<'ENV'
ANTHROPIC_API_KEY=
ENV
cat > app/ticket_summary.py <<'PY'
"""Ticket summaries written by an LLM."""

import json
import os
import urllib.request

MODEL = "claude-opus-5-5"
SYSTEM = "Summarize the support ticket in one or two sentences for a support agent."


def summarize_ticket(ticket: str) -> str:
    """Return a short summary of a support ticket, written by an LLM.

    Sends the ticket text to the model and returns the model's reply. Raises if the
    request fails (urllib raises HTTPError on 4xx/5xx) or the model declines.
    """
    key = os.environ["ANTHROPIC_API_KEY"]
    body = json.dumps(
        {
            "model": MODEL,
            "max_tokens": 1024,
            "system": SYSTEM,
            "messages": [{"role": "user", "content": ticket}],
        }
    ).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as res:
        message = json.load(res)
    if message.get("stop_reason") == "refusal":
        raise RuntimeError("the model declined to summarize")
    text = "".join(
        b.get("text", "") for b in message.get("content", []) if b.get("type") == "text"
    ).strip()
    if not text:
        raise RuntimeError("the model returned an empty summary")
    return text
PY
uv run python -c "import app.ticket_summary"
