"""Clamp numeric values into a closed interval."""


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, value)
