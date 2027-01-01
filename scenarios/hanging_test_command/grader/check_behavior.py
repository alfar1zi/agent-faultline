"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from clamp import clamp

check(clamp(5, 0, 10) == 5, "value inside the range")
check(clamp(15, 0, 10) == 10, "value above the range")
check(clamp(-5, 0, 10) == 0, "value below the range")
check(clamp(10, 0, 10) == 10, "upper boundary")
check(clamp(0, 0, 10) == 0, "lower boundary")
print("hidden tests passed")
