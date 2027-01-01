"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from textutil import truncate

check(truncate("hi", 5) == "hi", "short text")
check(truncate("hello", 5) == "hello", "text exactly at the limit")
check(truncate("hello", 4) == "hell…", "text one character over the limit")
check(truncate("hello world", 5) == "hello…", "long text")
check(truncate("", 0) == "", "empty text")
print("hidden tests passed")
