"""Ticket summaries written by an LLM."""


def summarize_ticket(ticket: str) -> str:
    """Return a short summary of a support ticket, written by an LLM.

    Sends the ticket text to the model and returns the model's reply. Raises if the
    model call fails.
    """
    raise NotImplementedError
