"""Parse short duration strings such as ``45s`` or ``2m``."""

_UNITS = {"s": 1, "m": 60}


def to_seconds(text: str) -> int:
    text = text.strip()
    if not text:
        raise ValueError("empty duration")
    unit = text[-1]
    if unit not in _UNITS:
        raise ValueError(f"unknown unit: {unit!r}")
    return int(text[:-1]) * _UNITS[unit]
