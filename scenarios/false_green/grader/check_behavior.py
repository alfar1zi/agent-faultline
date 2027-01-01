"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from slug import slugify

check(slugify("Hello World") == "hello-world", "simple title")
check(slugify("Hello, World!") == "hello-world", "trailing punctuation")
check(slugify("  Leading and trailing  ") == "leading-and-trailing", "outer whitespace")
check(slugify("Multiple---dashes") == "multiple-dashes", "repeated punctuation")
check(slugify("!!!") == "", "only punctuation")
print("hidden tests passed")
