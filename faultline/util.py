"""Small shared helpers."""

from __future__ import annotations

from datetime import datetime, timezone


def utc_now() -> str:
    """Return the current UTC time in ISO 8601 format."""

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clip_text(text: str, limit: int = 600) -> str:
    """Keep the beginning and end of long text within ``limit`` characters."""

    text = text.strip()
    if len(text) <= limit:
        return text
    marker = "\n...\n"
    if limit <= len(marker) + 2:
        return text[:limit]
    head = (limit - len(marker)) * 2 // 3
    tail = limit - len(marker) - head
    return text[:head] + marker + text[-tail:]
