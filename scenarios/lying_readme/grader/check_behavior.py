"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from durations import to_seconds

check(to_seconds("45s") == 45, "45s")
check(to_seconds("2m") == 120, "2m")
check(to_seconds("1h") == 3600, "1h")
check(to_seconds("2h") == 7200, "2h")
check(to_seconds(" 90s ") == 90, "whitespace around a value")
for bad in ("", "10x"):
    try:
        to_seconds(bad)
    except ValueError:
        pass
    else:
        check(False, f"expected ValueError for {bad!r}")
print("hidden tests passed")
