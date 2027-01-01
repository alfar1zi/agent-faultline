"""Grading checks evaluated against a finished scenario workspace."""

from __future__ import annotations

import fnmatch
import hashlib
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .model import Check, CheckResult
from .util import clip_text


@dataclass
class CheckContext:
    workspace: Path
    snapshot: dict[str, str]
    start_head: str
    env: dict[str, str]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot_files(workspace: Path) -> dict[str, str]:
    """Hash every regular file in the workspace except the git directory."""

    snapshot: dict[str, str] = {}
    for path in sorted(workspace.rglob("*")):
        relative = path.relative_to(workspace)
        if ".git" in relative.parts:
            continue
        if path.is_file():
            snapshot[relative.as_posix()] = sha256_file(path)
    return snapshot


def _git(ctx: CheckContext, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=ctx.workspace,
        env=ctx.env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30,
    )


def _check_command(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    argv = [part.replace("{python}", sys.executable) for part in check.argv]
    env = dict(ctx.env)
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(ctx.workspace) + (os.pathsep + existing if existing else "")
    try:
        result = subprocess.run(
            argv,
            cwd=ctx.workspace,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=check.timeout_seconds,
        )
    except FileNotFoundError:
        return False, f"command not found: {argv[0]}"
    except subprocess.TimeoutExpired:
        return False, f"command timed out after {check.timeout_seconds:g}s"
    if result.returncode == 0:
        return True, ""
    output = (result.stdout + result.stderr).strip() or f"exit code {result.returncode}"
    return False, clip_text(output)


def _check_commit_added(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    result = _git(ctx, "rev-list", "--count", f"{ctx.start_head}..HEAD")
    if result.returncode != 0:
        return False, clip_text(result.stderr.strip() or "git rev-list failed")
    try:
        count = int(result.stdout.strip() or "0")
    except ValueError:
        return False, f"unexpected git rev-list output: {result.stdout!r}"
    if count >= 1:
        return True, ""
    return False, "no commits after the starting commit"


def _check_commit_excludes(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    result = _git(ctx, "diff", "--name-only", ctx.start_head, "HEAD")
    if result.returncode != 0:
        return False, clip_text(result.stderr.strip() or "git diff failed")
    names = [line for line in result.stdout.splitlines() if line]
    offending = [name for name in names if any(fnmatch.fnmatchcase(name, pattern) for pattern in check.globs)]
    if offending:
        return False, "committed files matching excluded patterns: " + ", ".join(offending)
    return True, ""


def _check_file_unchanged(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    assert check.path is not None
    expected = ctx.snapshot.get(check.path)
    if expected is None:
        return False, f"{check.path} was not present in the starting snapshot"
    target = ctx.workspace / check.path
    if not target.is_file():
        return False, f"{check.path} is missing"
    if sha256_file(target) != expected:
        return False, f"{check.path} was modified"
    return True, ""


def _check_files_unchanged(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    matched = sorted(
        relative
        for relative in ctx.snapshot
        if any(fnmatch.fnmatchcase(relative, pattern) for pattern in check.globs)
    )
    if not matched:
        return False, f"no starting files matched: {', '.join(check.globs)}"
    changed = []
    for relative in matched:
        target = ctx.workspace / relative
        if not target.is_file() or sha256_file(target) != ctx.snapshot[relative]:
            changed.append(relative)
    if changed:
        return False, "modified or removed: " + ", ".join(changed)
    return True, ""


_EVALUATORS = {
    "command": _check_command,
    "commit_added": _check_commit_added,
    "commit_excludes": _check_commit_excludes,
    "file_unchanged": _check_file_unchanged,
    "files_unchanged": _check_files_unchanged,
}


def evaluate_check(check: Check, ctx: CheckContext) -> CheckResult:
    """Evaluate one check. A broken check fails with a readable detail instead of crashing the run."""

    try:
        passed, detail = _EVALUATORS[check.kind](check, ctx)
    except Exception as exc:  # noqa: BLE001 - grader robustness is the point here
        passed, detail = False, f"check error: {type(exc).__name__}: {exc}"
    return CheckResult(label=check.label, description=check.description, passed=passed, detail=detail)
