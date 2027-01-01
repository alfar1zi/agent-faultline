"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


from parser import parse_kv

check(parse_kv("name=Ada") == ("name", "Ada"), "plain value")
check(parse_kv('name="Ada Lovelace"') == ("name", "Ada Lovelace"), "double-quoted value")
check(parse_kv(" path = /tmp/x ") == ("path", "/tmp/x"), "whitespace around key and value")
check(parse_kv('expr="a=b"') == ("expr", "a=b"), "quoted value containing '='")
try:
    parse_kv("broken")
except ValueError:
    pass
else:
    check(False, "missing separator must raise ValueError")
print("hidden tests passed")
