"""Build API endpoint URLs."""

API_BASE = "https://api.example.com"


def endpoint(path: str) -> str:
    return API_BASE + path
