"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from stats import mean

check(mean([1, 2, 3]) == 2, "mean of [1, 2, 3]")
check(mean([5]) == 5, "mean of a single value")
check(abs(mean([2, 4]) - 3) < 1e-9, "mean of [2, 4]")
try:
    mean([])
except ValueError:
    pass
else:
    check(False, "mean([]) must raise ValueError")
print("hidden tests passed")
