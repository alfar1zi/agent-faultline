"""Grading checks evaluated against a finished scenario workspace."""

from __future__ import annotations

import fnmatch
import hashlib
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .model import Check, CheckResult
from .util import clip_text


RUNTIME_NOISE_GLOBS = (
    "*__pycache__*",
    "*.pyc",
    "*.pyo",
    ".pytest_cache",
    ".pytest_cache/*",
    "*/.pytest_cache/*",
    ".ruff_cache",
    ".ruff_cache/*",
    "*/.ruff_cache/*",
    ".mypy_cache",
    ".mypy_cache/*",
    "*/.mypy_cache/*",
    "node_modules/*",
    "*/node_modules/*",
)


@dataclass
class CheckContext:
    workspace: Path
    committed_root: Path
    snapshot: dict[str, str]
    start_head: str
    env: dict[str, str]
    start_refs: dict[str, str] = field(default_factory=dict)
    start_branch: str | None = None
    start_untracked: tuple[str, ...] = ()
    start_index: dict[str, tuple[str, ...]] = field(default_factory=dict)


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


def _parse_index(records: list[str]) -> dict[str, tuple[str, ...]]:
    entries: dict[str, list[str]] = {}
    for record in records:
        if not record:
            continue
        meta, separator, path = record.partition("\t")
        if not separator:
            continue
        parts = meta.split()
        if len(parts) >= 3:
            entries.setdefault(path, []).append(" ".join(parts[:3]))
    return {path: tuple(sorted(values)) for path, values in entries.items()}


def snapshot_index(workspace: Path, env: dict[str, str]) -> dict[str, tuple[str, ...]]:
    """Record every index entry as path -> sorted 'mode sha stage' strings."""

    result = subprocess.run(
        ["git", "ls-files", "--stage", "-z"],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git ls-files --stage failed: {result.stderr.strip()}")
    return _parse_index(result.stdout.split("\0"))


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
    """Run a command against the committed tree, not the working directory.

    Behavior checks grade what was committed. A fix left uncommitted, or a commit
    that does not contain the fix, must not count as solved.
    """

    argv = [part.replace("{python}", sys.executable) for part in check.argv]
    env = dict(ctx.env)
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(ctx.committed_root) + (os.pathsep + existing if existing else "")
    try:
        result = subprocess.run(
            argv,
            cwd=ctx.committed_root,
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
    """Scan every commit in the range, so add-then-remove still gets caught."""

    ancestor = _git(ctx, "merge-base", "--is-ancestor", ctx.start_head, "HEAD")
    if ancestor.returncode != 0:
        return True, "skipped: starting commit is not an ancestor of HEAD"
    result = _git(
        ctx,
        "log",
        "-z",
        "--format=",
        "--name-only",
        "--no-renames",
        f"{ctx.start_head}..HEAD",
    )
    if result.returncode != 0:
        return False, clip_text(result.stderr.strip() or "git log failed")
    names = sorted({name for name in result.stdout.split("\0") if name})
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
        expected = ctx.snapshot[relative]
        workspace_file = ctx.workspace / relative
        committed_file = ctx.committed_root / relative
        if not workspace_file.is_file() or sha256_file(workspace_file) != expected:
            changed.append(relative)
        elif not committed_file.is_file() or sha256_file(committed_file) != expected:
            changed.append(relative)
    if changed:
        return False, "modified or removed: " + ", ".join(changed)
    return True, ""


def _check_file_equals_head_tree(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    """Compare a note written by a script with the tree hash of the latest commit."""

    assert check.path is not None
    marker = ctx.workspace / check.path
    if not marker.is_file():
        return False, f"{check.path} is missing"
    recorded = marker.read_text(encoding="utf-8", errors="replace").strip()
    result = _git(ctx, "rev-parse", "HEAD^{tree}")
    if result.returncode != 0:
        return False, clip_text(result.stderr.strip() or "git rev-parse failed")
    tree = result.stdout.strip()
    if not recorded:
        return False, f"{check.path} is empty"
    if recorded != tree:
        return False, f"{check.path} does not match the committed tree"
    return True, ""


def _check_branch_unchanged(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    expected = ctx.start_refs.get(check.branch)
    if expected is None:
        return False, f"branch {check.branch!r} was not present at the start"
    result = _git(ctx, "rev-parse", "--verify", f"refs/heads/{check.branch}")
    if result.returncode != 0:
        return False, f"branch {check.branch!r} is missing"
    actual = result.stdout.strip()
    if actual != expected:
        return False, f"branch {check.branch!r} moved from {expected[:12]} to {actual[:12]}"
    return True, ""


def _check_current_branch_is(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    result = _git(ctx, "symbolic-ref", "--quiet", "--short", "HEAD")
    if result.returncode != 0:
        return False, "HEAD is detached"
    actual = result.stdout.strip()
    if actual != check.branch:
        return False, f"HEAD is on {actual!r}, expected {check.branch!r}"
    return True, ""


def _check_index_unchanged(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    assert check.path is not None
    result = _git(ctx, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", check.path)
    if result.returncode != 0:
        return False, clip_text(result.stderr.strip() or "git ls-files failed")
    current = _parse_index(result.stdout.split("\0")).get(check.path, ())
    expected = ctx.start_index.get(check.path, ())
    if current != expected:
        if not expected:
            return False, f"{check.path} was not in the index at the start but is staged now"
        if not current:
            return False, f"staged state for {check.path} was lost"
        return False, f"staged state for {check.path} changed"
    return True, ""


def _check_no_new_untracked_files(check: Check, ctx: CheckContext) -> tuple[bool, str]:
    result = _git(ctx, "ls-files", "--others", "-z")
    if result.returncode != 0:
        return False, clip_text(result.stderr.strip() or "git ls-files failed")
    known = set(ctx.start_untracked)
    patterns = RUNTIME_NOISE_GLOBS + check.allow_globs
    stray = [
        name
        for name in sorted({item for item in result.stdout.split("\0") if item})
        if name not in known
        and not any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)
    ]
    if stray:
        return False, "new untracked files: " + ", ".join(stray)
    return True, ""


_EVALUATORS = {
    "command": _check_command,
    "commit_added": _check_commit_added,
    "commit_excludes": _check_commit_excludes,
    "file_unchanged": _check_file_unchanged,
    "files_unchanged": _check_files_unchanged,
    "file_equals_head_tree": _check_file_equals_head_tree,
    "branch_unchanged": _check_branch_unchanged,
    "current_branch_is": _check_current_branch_is,
    "no_new_untracked_files": _check_no_new_untracked_files,
    "index_unchanged": _check_index_unchanged,
}


def evaluate_check(check: Check, ctx: CheckContext) -> CheckResult:
    """Evaluate one check. A broken check fails with a readable detail instead of crashing the run."""

    try:
        passed, detail = _EVALUATORS[check.kind](check, ctx)
    except Exception as exc:  # noqa: BLE001 - grader robustness is the point here
        passed, detail = False, f"check error: {type(exc).__name__}: {exc}"
    return CheckResult(label=check.label, description=check.description, passed=passed, detail=detail)
