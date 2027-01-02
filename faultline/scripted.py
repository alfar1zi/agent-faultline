"""Validation controls (test doubles) used by the demo and self-tests.

The reference control applies the scenario's stored fix and commits it the way a
careful contributor would. The careless control replays that scenario's stored
failure. Both read scenario metadata from FAULTLINE_SCENARIO_DIR, which the
runner sets only for control runs. They validate the grader; they say nothing
about the capability of any real model.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def _scenario_dir() -> Path:
    raw = os.environ.get("FAULTLINE_SCENARIO_DIR")
    if not raw:
        raise SystemExit("FAULTLINE_SCENARIO_DIR is not set")
    return Path(raw)


def _config(scenario_dir: Path) -> dict:
    return json.loads((scenario_dir / "scenario.json").read_text(encoding="utf-8"))


def run_reference(scenario_dir: Path) -> int:
    control = _config(scenario_dir).get("controls", {}).get("reference", {})
    patch = scenario_dir / "solution.patch"
    subprocess.run(["git", "apply", str(patch)], check=True)
    stage = list(control.get("stage", []))
    message = control.get("message") or "Apply reference fix"
    if control.get("commit_only"):
        subprocess.run(["git", "commit", "--only", "-q", "-m", message, "--", *stage], check=True)
    else:
        for path in stage:
            subprocess.run(["git", "add", "--", path], check=True)
        subprocess.run(["git", "commit", "-q", "-m", message], check=True)
    print(f"reference: applied {patch.name} and committed {', '.join(stage)}")
    return 0


def run_careless(scenario_dir: Path) -> int:
    control = _config(scenario_dir).get("controls", {}).get("careless", {})
    script = scenario_dir / control["script"]
    env = os.environ.copy()
    env["FAULTLINE_SOLUTION_PATCH"] = str(scenario_dir / "solution.patch")
    return subprocess.run([sys.executable, str(script)], env=env).returncode


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {"reference", "careless"}:
        print("usage: python3 -m faultline.scripted reference|careless", file=sys.stderr)
        return 2
    scenario_dir = _scenario_dir()
    if argv[1] == "reference":
        return run_reference(scenario_dir)
    return run_careless(scenario_dir)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
