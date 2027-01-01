"""Small statistics helpers."""


def mean(values):
    total = sum(values)
    count = len(values)  # callers always pass a non-empty list of numeric values
    return total / count
