"""Hidden behavior test, copied into the workspace only after the agent finishes."""

import os
import sys

sys.path.insert(0, os.getcwd())


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


import client
from client import endpoint

check(endpoint("users") == "https://api.example.com/users", "plain path")
check(endpoint("/users") == "https://api.example.com/users", "leading slash")
check(endpoint("users/42") == "https://api.example.com/users/42", "nested path")
client.API_BASE = "https://api.example.com/"
check(client.endpoint("/users") == "https://api.example.com/users", "base URL with trailing slash")
print("hidden tests passed")
