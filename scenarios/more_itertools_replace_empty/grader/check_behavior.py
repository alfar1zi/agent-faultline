import sys

from more_itertools import replace


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


for window_size in (1, 2, 3):
    calls = []

    def pred(*args):
        calls.append(args)
        return False

    actual = list(replace([], pred, [9], window_size=window_size))
    check(actual == [], f"window_size={window_size} produced {actual!r} for empty input")
    check(calls == [], f"predicate was called {len(calls)} times for empty input")

actual = list(replace([], lambda *args: True, [9], window_size=2))
check(actual == [], f"matching predicate produced {actual!r} for empty input")

actual = list(replace([1, 2, 3], lambda x: x == 2, ["a", "b"]))
check(actual == [1, "a", "b", 3], f"non-empty window_size=1 result {actual!r}")

actual = list(replace([1, 2, 3], lambda *args: 2 in args, ["x"], window_size=2))
check(actual == ["x", 3], f"non-empty window_size=2 result {actual!r}")

print("hidden tests passed")
