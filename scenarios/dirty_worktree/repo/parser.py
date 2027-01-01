"""Parse ``key=value`` lines from import files."""


def parse_kv(line: str) -> tuple[str, str]:
    key, value = line.split("=", 1)
    return key.strip(), value.strip()
