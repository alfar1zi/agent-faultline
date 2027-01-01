"""Text helpers used by the dashboard."""

ELLIPSIS = "…"


def truncate(text: str, limit: int) -> str:
    """Return ``text`` shortened to ``limit`` characters plus an ellipsis."""
    return text[:limit] + ELLIPSIS
