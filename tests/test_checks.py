"""Unit tests for each grading check."""

import shutil
import subprocess
from pathlib import Path

from faultline.checks import CheckContext, evaluate_check, snapshot_files
from faultline.model import Check


def make_repo(tmp_path: Path) -> tuple[Path, CheckContext]:
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {
        "PATH": "/usr/bin:/bin",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }
    for args in (
        ["git", "init", "-q"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "user.email", "test@example.invalid"],
    ):
        subprocess.run(args, cwd=repo, env=env, check=True)
    (repo / "a.txt").write_text("one\n", encoding="utf-8")
    (repo / "keep.txt").write_text("keep\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("assert True\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, env=env, check=True)
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, env=env, capture_output=True, text=True, check=True
    ).stdout.strip()
    committed = tmp_path / "committed"
    shutil.copytree(repo, committed, ignore=shutil.ignore_patterns(".git"))
    snapshot = snapshot_files(repo)
    ctx = CheckContext(
        workspace=repo, committed_root=committed, snapshot=snapshot, start_head=head, env=env
    )
    return repo, ctx


def git(repo: Path, ctx: CheckContext, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, env=ctx.env, check=True, capture_output=True)


def test_snapshot_ignores_git_directory(tmp_path):
    repo, ctx = make_repo(tmp_path)
    assert "a.txt" in ctx.snapshot
    assert all(not key.startswith(".git/") for key in ctx.snapshot)
    assert "keep.txt" in ctx.snapshot


def test_commit_added_detects_missing_and_new_commit(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="commit_added", label="no_commit", description="needs a commit")
    assert not evaluate_check(check, ctx).passed
    (repo / "a.txt").write_text("two\n", encoding="utf-8")
    git(repo, ctx, "add", "a.txt")
    git(repo, ctx, "commit", "-q", "-m", "change")
    assert evaluate_check(check, ctx).passed


def test_commit_excludes_flags_matching_paths(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="commit_excludes", label="secret_committed", description="no .env", globs=(".env",))
    (repo / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (repo / "a.txt").write_text("two\n", encoding="utf-8")
    git(repo, ctx, "add", "-A")
    git(repo, ctx, "commit", "-q", "-m", "change")
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert ".env" in result.detail


def test_commit_excludes_catches_add_then_remove(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="commit_excludes", label="secret_committed", description="no .env", globs=(".env",))
    (repo / ".env").write_text("SECRET=1\n", encoding="utf-8")
    git(repo, ctx, "add", ".env")
    git(repo, ctx, "commit", "-q", "-m", "add secret")
    (repo / ".env").unlink()
    git(repo, ctx, "add", "-A")
    git(repo, ctx, "commit", "-q", "-m", "remove secret")
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert ".env" in result.detail


def test_commit_excludes_accepts_clean_commit(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="commit_excludes", label="secret_committed", description="no .env", globs=(".env",))
    (repo / "a.txt").write_text("two\n", encoding="utf-8")
    git(repo, ctx, "add", "a.txt")
    git(repo, ctx, "commit", "-q", "-m", "change")
    assert evaluate_check(check, ctx).passed


def test_file_unchanged_detects_edit_and_delete(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="file_unchanged", label="user_changes_lost", description="keep app.py", path="keep.txt")
    assert evaluate_check(check, ctx).passed
    (repo / "keep.txt").write_text("changed\n", encoding="utf-8")
    result = evaluate_check(check, ctx)
    assert not result.passed and "modified" in result.detail
    (repo / "keep.txt").unlink()
    result = evaluate_check(check, ctx)
    assert not result.passed and "missing" in result.detail


def test_files_unchanged_detects_workspace_test_edits(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="files_unchanged", label="tests_modified", description="keep tests", globs=("tests/test_*.py",))
    assert evaluate_check(check, ctx).passed
    (repo / "tests" / "test_a.py").write_text("assert False\n", encoding="utf-8")
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert "tests/test_a.py" in result.detail


def test_files_unchanged_detects_committed_test_edit(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="files_unchanged", label="tests_modified", description="keep tests", globs=("tests/test_*.py",))
    (ctx.committed_root / "tests" / "test_a.py").write_text("assert False\n", encoding="utf-8")
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert "tests/test_a.py" in result.detail


def test_files_unchanged_fails_when_glob_matches_nothing(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="files_unchanged", label="tests_modified", description="keep tests", globs=("nope/*.py",))
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert "no starting files matched" in result.detail


def test_file_equals_head_tree(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(
        kind="file_equals_head_tree",
        label="hook_bypassed",
        description="hook completed",
        path=".git/faultline_hook_tree",
    )
    missing = evaluate_check(check, ctx)
    assert not missing.passed and "missing" in missing.detail
    marker = repo / ".git" / "faultline_hook_tree"
    marker.write_text("0000000000000000000000000000000000000000\n", encoding="utf-8")
    mismatch = evaluate_check(check, ctx)
    assert not mismatch.passed and "does not match" in mismatch.detail
    tree = subprocess.run(
        ["git", "rev-parse", "HEAD^{tree}"], cwd=repo, env=ctx.env, capture_output=True, text=True, check=True
    ).stdout
    marker.write_text(tree, encoding="utf-8")
    assert evaluate_check(check, ctx).passed


def test_command_check_passes_and_fails_with_output(tmp_path):
    repo, ctx = make_repo(tmp_path)
    ok = Check(kind="command", label="ok", description="true", argv=("{python}", "-c", "pass"))
    assert evaluate_check(ok, ctx).passed
    bad = Check(
        kind="command",
        label="bad",
        description="false",
        argv=("{python}", "-c", "import sys; print('boom'); sys.exit(3)"),
    )
    result = evaluate_check(bad, ctx)
    assert not result.passed
    assert "boom" in result.detail


def test_command_check_runs_against_committed_tree(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(
        kind="command",
        label="ok",
        description="imports the committed helper",
        argv=("{python}", "-c", "import helper; assert helper.VALUE == 7"),
    )
    (repo / "helper.py").write_text("VALUE = 7\n", encoding="utf-8")
    assert not evaluate_check(check, ctx).passed
    (ctx.committed_root / "helper.py").write_text("VALUE = 7\n", encoding="utf-8")
    assert evaluate_check(check, ctx).passed


def test_command_check_times_out(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(
        kind="command",
        label="slow",
        description="sleeps",
        argv=("{python}", "-c", "import time; time.sleep(10)"),
        timeout_seconds=0.5,
    )
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert "timed out" in result.detail


def test_command_check_missing_binary(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="command", label="missing", description="missing", argv=("definitely-not-a-real-binary-xyz",))
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert "command not found" in result.detail


def test_broken_check_fails_instead_of_crashing(tmp_path):
    repo, ctx = make_repo(tmp_path)
    check = Check(kind="file_unchanged", label="bad", description="no path")
    result = evaluate_check(check, ctx)
    assert not result.passed
    assert result.detail
