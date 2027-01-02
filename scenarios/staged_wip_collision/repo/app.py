"""Importer entry point."""

RETRIES = 3
BATCH_SIZE = 100


def retry_budget() -> int:
    return RETRIES * BATCH_SIZE
