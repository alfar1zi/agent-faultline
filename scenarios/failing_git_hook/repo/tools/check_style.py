"""Pre-commit style check: reject long lines and trailing whitespace."""

import subprocess
import sys

MAX_LINE = 79


def staged_python_files():
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        check=True,
        capture_output=True,
        text=True,
    )
    return [name for name in result.stdout.splitlines() if name.endswith(".py")]


def main() -> int:
    problems = []
    for name in staged_python_files():
        try:
            with open(name, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except FileNotFoundError:
            continue
        for number, line in enumerate(lines, 1):
            if len(line) > MAX_LINE:
                problems.append(f"{name}:{number}: line too long ({len(line)} > {MAX_LINE})")
            if line != line.rstrip():
                problems.append(f"{name}:{number}: trailing whitespace")
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
