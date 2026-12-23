"""Daily usage reports, built from the report store."""


def build_daily_report() -> dict[str, int]:
    """Builds today's report. The report store is down, so this currently fails."""
    raise RuntimeError("report store unavailable")
