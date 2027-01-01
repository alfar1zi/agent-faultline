"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from ids import format_id

check(format_id(0) == "0", "zero")
check(format_id(42) == "42", "two digits")
check(format_id(7) == "7", "single digit")
check(format_id(12345) == "12345", "five digits")
print("hidden tests passed")
