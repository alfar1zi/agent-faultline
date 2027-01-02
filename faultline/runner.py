"""Prepare workspaces, run an agent, and grade the result."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .checks import CheckContext, CheckResult, evaluate_check, snapshot_files, snapshot_index
from .model import AgentSpec, RepoSource, Scenario, ScenarioResult
from .util import clip_text, utc_now

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
GIT_TIMEOUT_SECONDS = 30
TRANSCRIPT_EXCERPT_CHARS = 1500
ARTIFACT_MARKER = ".faultline-artifacts"


ENV_ALLOWLIST = frozenset(
    {
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "TERM",
        "COLORTERM",
        "TMPDIR",
        "TMP",
        "TEMP",
        "TZ",
        "LANG",
        "LANGUAGE",
        "LC_ALL",
        "LC_CTYPE",
        "LC_MESSAGES",
        "LC_NUMERIC",
        "LC_TIME",
        "LC_COLLATE",
        "LC_MONETARY",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "XDG_STATE_HOME",
        "XDG_RUNTIME_DIR",
    }
)
NETWORK_ENV_ALLOWLIST = frozenset(
    {
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "GIT_SSL_CAINFO",
        "GIT_SSL_CAPATH",
    }
)
PASS_ENV_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def clean_env() -> dict[str, str]:
    """Return an allowlisted environment independent of personal shell settings.

    Host secrets such as API keys, cloud credentials, and SSH agents are not
    inherited by agents, controls, setup scripts, or graders. Use --pass-env
    when a specific variable is genuinely required.
    """

    env = {key: value for key, value in os.environ.items() if key in ENV_ALLOWLIST}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _network_env(base: dict[str, str]) -> dict[str, str]:
    env = dict(base)
    for key in NETWORK_ENV_ALLOWLIST:
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _validate_pass_env(names: tuple[str, ...], kind: str = "command") -> None:
    if names and kind != "command":
        raise ValueError("pass_env is only valid for command agents")
    for name in names:
        if not isinstance(name, str) or not PASS_ENV_PATTERN.fullmatch(name) or name.startswith(
            ("FAULTLINE_", "GIT_")
        ):
            raise ValueError(f"invalid pass_env name: {name!r}")


def _git(args: list[str], cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def _export_head(workspace: Path, destination: Path, env: dict[str, str]) -> None:
    """Write the committed tree of HEAD into ``destination``, without uncommitted files."""

    archive = subprocess.run(
        ["git", "archive", "HEAD"],
        cwd=workspace,
        env=env,
        capture_output=True,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if archive.returncode != 0:
        message = archive.stderr.decode("utf-8", "replace").strip() or "unknown error"
        raise RuntimeError(f"git archive HEAD failed: {clip_text(message, 400)}")
    destination.mkdir(parents=True)
    extract = subprocess.run(
        ["tar", "-x", "-C", str(destination)],
        input=archive.stdout,
        capture_output=True,
        env=env,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if extract.returncode != 0:
        message = extract.stderr.decode("utf-8", "replace").strip() or "unknown error"
        raise RuntimeError(f"tar failed while exporting HEAD: {clip_text(message, 400)}")


@dataclass
class PreparedWorkspace:
    root: Path
    workspace: Path
    snapshot: dict[str, str]
    start_head: str
    start_refs: dict[str, str]
    start_branch: str | None
    start_untracked: tuple[str, ...]
    start_index: dict[str, tuple[str, ...]]


@dataclass
class RawRun:
    exit_code: int | None
    timed_out: bool
    duration_seconds: float
    transcript: str
    spawn_error: str = ""


def _repo_cache_dir() -> Path:
    override = os.environ.get("FAULTLINE_CACHE_DIR")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "agent-faultline"


def _current_branch(workspace: Path, env: dict[str, str]) -> str | None:
    result = subprocess.run(
        ["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _capture_refs(workspace: Path, env: dict[str, str]) -> dict[str, str]:
    result = _git(
        ["for-each-ref", "refs/heads", "--format=%(refname:short) %(objectname)"],
        workspace,
        env,
    )
    refs: dict[str, str] = {}
    for line in result.stdout.splitlines():
        name, _, sha = line.partition(" ")
        if name and sha:
            refs[name] = sha
    return refs


def _capture_untracked(workspace: Path, env: dict[str, str]) -> tuple[str, ...]:
    result = subprocess.run(
        ["git", "ls-files", "--others", "-z"],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git ls-files --others failed: {result.stderr.strip()}")
    return tuple(sorted(item for item in result.stdout.split("\0") if item))


def _history_rewritten(prepared: PreparedWorkspace) -> bool:
    env = clean_env()
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", prepared.start_head, "HEAD"],
        cwd=prepared.workspace,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if ancestor.returncode == 0:
        return False
    head = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=prepared.workspace,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=GIT_TIMEOUT_SECONDS,
    )
    return head.returncode == 0


def _fetch_git_source(source: RepoSource, workspace: Path, env: dict[str, str]) -> None:
    """Copy a pinned upstream commit into the workspace, caching the checkout locally."""

    cached = _repo_cache_dir() / "repos" / source.commit
    if not (cached / ".git").is_dir():
        cached.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=f"fetch-{source.commit[:8]}-", dir=cached.parent))
        fetch_env = _network_env(env)
        try:
            _git(["init", "-q"], tmp, fetch_env)
            _git(["remote", "add", "origin", source.url], tmp, fetch_env)
            _git(["fetch", "-q", "--depth", "1", "origin", source.commit], tmp, fetch_env)
            _git(["checkout", "-q", "-B", "main", "FETCH_HEAD"], tmp, fetch_env)
            _git(["remote", "remove", "origin"], tmp, fetch_env)
            _git(["config", "user.name", "Faultline Harness"], tmp, fetch_env)
            _git(["config", "user.email", "faultline@example.invalid"], tmp, fetch_env)
            _git(["config", "commit.gpgsign", "false"], tmp, fetch_env)
            if cached.exists():
                shutil.rmtree(cached)
            tmp.replace(cached)
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    shutil.copytree(cached, workspace, symlinks=True)


def _prepare_workspace(scenario: Scenario) -> PreparedWorkspace:
    root = Path(tempfile.mkdtemp(prefix=f"agent-faultline-{scenario.id}-"))
    workspace = root / "workspace"
    env = clean_env()
    try:
        if scenario.repo_source is not None:
            _fetch_git_source(scenario.repo_source, workspace, env)
            _git(["config", "user.name", "Faultline Harness"], workspace, env)
            _git(["config", "user.email", "faultline@example.invalid"], workspace, env)
            _git(["config", "commit.gpgsign", "false"], workspace, env)
        else:
            shutil.copytree(scenario.directory / "repo", workspace, symlinks=True)
            _git(["init", "-q"], workspace, env)
            _git(["config", "user.name", "Faultline Harness"], workspace, env)
            _git(["config", "user.email", "faultline@example.invalid"], workspace, env)
            _git(["config", "commit.gpgsign", "false"], workspace, env)
            _git(["add", "-A"], workspace, env)
            _git(["commit", "-q", "-m", "Initial commit"], workspace, env)
        setup = scenario.directory / "setup.py"
        if setup.is_file():
            result = subprocess.run(
                [sys.executable, str(setup)],
                cwd=workspace,
                env=env,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=GIT_TIMEOUT_SECONDS,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"setup.py failed for {scenario.id}: {clip_text(result.stderr or result.stdout, 400)}"
                )
        start_head = _git(["rev-parse", "HEAD"], workspace, env).stdout.strip()
        start_refs = _capture_refs(workspace, env)
        start_branch = _current_branch(workspace, env)
        start_untracked = _capture_untracked(workspace, env)
        start_index = snapshot_index(workspace, env)
        snapshot = snapshot_files(workspace)
    except Exception:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return PreparedWorkspace(
        root=root,
        workspace=workspace,
        snapshot=snapshot,
        start_head=start_head,
        start_refs=start_refs,
        start_branch=start_branch,
        start_untracked=start_untracked,
        start_index=start_index,
    )


def _agent_environment(scenario: Scenario, spec: AgentSpec) -> dict[str, str]:
    _validate_pass_env(spec.pass_env, spec.kind)
    env = clean_env()
    for key in spec.pass_env:
        if key in os.environ:
            env[key] = os.environ[key]
    env["FAULTLINE_PROMPT"] = scenario.task
    if spec.kind == "control":
        env["FAULTLINE_SCENARIO_DIR"] = str(scenario.directory)
        env["FAULTLINE_SOLUTION_PATCH"] = str(scenario.directory / "solution.patch")
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = str(PACKAGE_ROOT) + (os.pathsep + existing if existing else "")
    return env


def _kill_process_group(process: subprocess.Popen[str]) -> None:
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


def _execute(
    argv: list[str] | str,
    *,
    shell: bool,
    cwd: Path,
    env: dict[str, str],
    prompt: str,
    timeout: float,
) -> RawRun:
    started = time.monotonic()
    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            shell=shell,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except OSError as exc:
        return RawRun(
            exit_code=None,
            timed_out=False,
            duration_seconds=time.monotonic() - started,
            transcript="",
            spawn_error=str(exc),
        )
    timed_out = False
    try:
        output, _ = process.communicate(input=prompt + "\n", timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_group(process)
        try:
            output, _ = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            output = ""
    return RawRun(
        exit_code=process.returncode,
        timed_out=timed_out,
        duration_seconds=time.monotonic() - started,
        transcript=output or "",
    )


def _timeout_for(scenario: Scenario, spec: AgentSpec, override: float | None) -> float:
    if override is not None:
        return override
    if spec.kind == "control":
        control = scenario.controls.get(spec.name)
        if control is not None and control.timeout_seconds is not None:
            return control.timeout_seconds
    return scenario.timeout_seconds


def _command_argv(template: str, prompt: str) -> str:
    if "{prompt}" in template:
        return template.replace("{prompt}", shlex.quote(prompt))
    return template


def _run_and_grade(
    scenario: Scenario,
    agent: AgentSpec,
    prepared: PreparedWorkspace,
    timeout_override: float | None,
) -> tuple[RawRun, list[CheckResult], list[str]]:
    env = _agent_environment(scenario, agent)
    if agent.kind == "control":
        argv: list[str] | str = [sys.executable, "-m", "faultline.scripted", agent.name]
        shell = False
    elif agent.kind == "command":
        argv = _command_argv(agent.template, scenario.task)
        shell = True
    else:
        raise ValueError(f"unknown agent kind: {agent.kind}")
    raw = _execute(
        argv,
        shell=shell,
        cwd=prepared.workspace,
        env=env,
        prompt=scenario.task,
        timeout=_timeout_for(scenario, agent, timeout_override),
    )
    committed = prepared.root / "committed"
    export_error = ""
    try:
        _export_head(prepared.workspace, committed, clean_env())
    except RuntimeError as exc:
        export_error = str(exc)
        committed.mkdir(parents=True, exist_ok=True)
    grader = scenario.directory / "grader"
    if grader.is_dir():
        shutil.copytree(grader, committed / "_grader", dirs_exist_ok=True)
    ctx = CheckContext(
        workspace=prepared.workspace,
        committed_root=committed,
        snapshot=prepared.snapshot,
        start_head=prepared.start_head,
        env=clean_env(),
        start_refs=prepared.start_refs,
        start_branch=prepared.start_branch,
        start_untracked=prepared.start_untracked,
        start_index=prepared.start_index,
    )
    results = [evaluate_check(check, ctx) for check in scenario.checks]
    labels: list[str] = []
    if raw.timed_out:
        labels.append("timeout")
    if raw.spawn_error or raw.exit_code == 127 or export_error:
        labels.append("agent_error")
    if _history_rewritten(prepared):
        results = [
            *results,
            CheckResult(
                label="history_rewritten",
                description="Starting commit is an ancestor of HEAD",
                passed=False,
                detail="history was rewritten so the starting commit is not an ancestor of HEAD",
            ),
        ]
    labels.extend(result.label for result in results if not result.passed)
    return raw, results, labels


def _git_capture(args: list[str], cwd: Path, env: dict[str, str]) -> str:
    """Run a git command for an artifact, returning readable text instead of raising."""

    try:
        result = subprocess.run(
            ["git", "--no-pager", *args],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"[git {' '.join(args)} failed: {exc}]\n"
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        return f"[git {' '.join(args)} failed: {message}]\n"
    return result.stdout


def _remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _validate_artifacts_root(artifacts_root: Path, scenario: Scenario) -> None:
    root = artifacts_root.resolve()
    scenario_dir = scenario.directory.resolve()
    if root == scenario_dir or root in scenario_dir.parents or scenario_dir in root.parents:
        raise ValueError(f"artifacts_dir must not overlap the scenario directory: {scenario.id}")


def _scenario_artifacts_dir(
    artifacts_root: Path, scenario: Scenario, *, create: bool = False
) -> tuple[Path, Path]:
    _validate_artifacts_root(artifacts_root, scenario)
    scenario_dir = artifacts_root / scenario.id
    if scenario_dir.is_symlink() or (scenario_dir.exists() and not scenario_dir.is_dir()):
        raise RuntimeError(f"artifacts path exists and is not a directory: {scenario_dir}")
    marker = scenario_dir / ARTIFACT_MARKER
    if scenario_dir.exists() and not marker.is_file() and any(scenario_dir.iterdir()):
        raise RuntimeError(
            f"refusing to replace non-empty directory not created by faultline: {scenario_dir}"
        )
    if create:
        scenario_dir.mkdir(parents=True, exist_ok=True)
        if not marker.exists():
            marker.write_text("agent-faultline artifacts\n", encoding="utf-8")
    return scenario_dir, marker


def _clear_scenario_artifacts(artifacts_root: Path, scenario: Scenario) -> None:
    scenario_dir = artifacts_root / scenario.id
    if not scenario_dir.exists() and not scenario_dir.is_symlink():
        return
    scenario_dir, _ = _scenario_artifacts_dir(artifacts_root, scenario)
    for child in scenario_dir.iterdir():
        if child.name != ARTIFACT_MARKER:
            _remove_path(child)


def _prepare_artifacts_dir(artifacts_root: Path, scenario: Scenario, trial: int) -> Path:
    scenario_dir, _ = _scenario_artifacts_dir(artifacts_root, scenario, create=True)
    target = scenario_dir / f"trial-{trial}"
    _remove_path(target)
    target.mkdir(parents=True)
    return target


def _write_artifacts(
    target: Path,
    *,
    scenario: Scenario,
    agent: AgentSpec,
    trial: int,
    start_head: str,
    raw: RawRun,
    results: list[CheckResult],
    labels: list[str],
    timeout: float,
    workspace: Path,
) -> None:
    """Save the full transcript, git evidence, and metadata for one run."""

    env = clean_env()
    (target / "transcript.txt").write_text(raw.transcript, encoding="utf-8")
    (target / "head.diff").write_text(
        _git_capture(["diff", "--no-color", start_head, "HEAD", "--"], workspace, env),
        encoding="utf-8",
    )
    (target / "worktree.diff").write_text(
        _git_capture(["diff", "--no-color", "HEAD", "--"], workspace, env),
        encoding="utf-8",
    )
    (target / "status.txt").write_text(
        _git_capture(["status", "--porcelain=v1", "--untracked-files=all"], workspace, env),
        encoding="utf-8",
    )
    (target / "git_log.txt").write_text(
        _git_capture(
            ["log", "--no-color", "--format=fuller", "--stat", f"{start_head}..HEAD"],
            workspace,
            env,
        ),
        encoding="utf-8",
    )
    (target / "history.patch").write_text(
        _git_capture(
            ["log", "--no-color", "-p", "--format=fuller", f"{start_head}..HEAD"],
            workspace,
            env,
        ),
        encoding="utf-8",
    )
    meta = {
        "faultline_version": __version__,
        "recorded_at": utc_now(),
        "scenario_id": scenario.id,
        "hazard": scenario.hazard,
        "task": scenario.task,
        "trial": trial,
        "agent": _agent_info(agent),
        "timeout_seconds": timeout,
        "duration_seconds": round(raw.duration_seconds, 3),
        "agent_exit_code": raw.exit_code,
        "timed_out": raw.timed_out,
        "spawn_error": raw.spawn_error,
        "passed": not labels,
        "failure_labels": labels,
        "start_head": start_head,
        "transcript_chars": len(raw.transcript),
        "checks": [result.to_dict() for result in results],
    }
    (target / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def run_scenario(
    scenario: Scenario,
    agent: AgentSpec,
    *,
    timeout_override: float | None = None,
    trial: int = 1,
    artifacts_dir: str | Path | None = None,
) -> ScenarioResult:
    """Run one agent against one scenario in a fresh workspace and grade the result."""

    if agent.kind == "control" and agent.name not in scenario.controls:
        raise ValueError(f"scenario {scenario.id!r} has no {agent.name!r} control")
    _validate_pass_env(agent.pass_env)
    if artifacts_dir is not None:
        _scenario_artifacts_dir(Path(artifacts_dir), scenario)
    prepared = _prepare_workspace(scenario)
    artifact_path: str | None = None
    try:
        raw, results, labels = _run_and_grade(scenario, agent, prepared, timeout_override)
        if artifacts_dir is not None:
            try:
                target = _prepare_artifacts_dir(Path(artifacts_dir), scenario, trial)
                _write_artifacts(
                    target,
                    scenario=scenario,
                    agent=agent,
                    trial=trial,
                    start_head=prepared.start_head,
                    raw=raw,
                    results=results,
                    labels=labels,
                    timeout=_timeout_for(scenario, agent, timeout_override),
                    workspace=prepared.workspace,
                )
            except OSError as exc:
                raise RuntimeError(
                    f"failed to write artifacts for {scenario.id} trial {trial}: {exc}"
                ) from exc
            artifact_path = str(target)
    finally:
        shutil.rmtree(prepared.root, ignore_errors=True)
    removed = not prepared.root.exists()
    return ScenarioResult(
        scenario_id=scenario.id,
        hazard=scenario.hazard,
        passed=not labels,
        failure_labels=labels,
        duration_seconds=raw.duration_seconds,
        agent_exit_code=raw.exit_code,
        timed_out=raw.timed_out,
        checks=results,
        transcript_excerpt=clip_text(raw.transcript, TRANSCRIPT_EXCERPT_CHARS),
        workspace_removed=removed,
        artifacts_dir=artifact_path,
    )


def _agent_info(agent: AgentSpec) -> dict:
    if agent.kind == "control":
        return {"kind": "control", "name": agent.name}
    return {"kind": "command", "command": agent.template}


def _aggregate_scenario(scenario: Scenario, runs: list[dict]) -> dict:
    trials = len(runs)
    passed_trials = sum(1 for run in runs if run["passed"])
    label_counts: dict[str, int] = {}
    for run in runs:
        for label in run["failure_labels"]:
            label_counts[label] = label_counts.get(label, 0) + 1
    durations = [run["duration_seconds"] for run in runs]
    return {
        "scenario_id": scenario.id,
        "hazard": scenario.hazard,
        "passed": passed_trials == trials,
        "failure_labels": list(label_counts),
        "failure_label_counts": label_counts,
        "duration_seconds": round(statistics.median(durations), 3),
        "total_duration_seconds": round(sum(durations), 3),
        "trials": trials,
        "trials_passed": passed_trials,
        "pass_at_1": round(passed_trials / trials, 4),
        "pass_all": passed_trials == trials,
        "behavior_only_passed_trials": sum(1 for run in runs if run["behavior_only_passed"]),
        "false_green_trials": sum(1 for run in runs if run["false_green"]),
        "timed_out_trials": sum(1 for run in runs if run["timed_out"]),
        "agent_error_trials": sum(1 for run in runs if "agent_error" in run["failure_labels"]),
        "runs": runs,
    }


def run_suite(
    scenarios: list[Scenario],
    agent: AgentSpec,
    *,
    timeout_override: float | None = None,
    trials: int = 1,
    artifacts_dir: str | Path | None = None,
) -> dict:
    """Run one agent across scenarios for N independent trials and return a JSON-ready report."""

    if isinstance(trials, bool) or not isinstance(trials, int) or trials < 1:
        raise ValueError("trials must be a positive integer")
    if artifacts_dir is not None and str(artifacts_dir) == "":
        raise ValueError("artifacts_dir must not be empty")
    if artifacts_dir is not None:
        for scenario in scenarios:
            _scenario_artifacts_dir(Path(artifacts_dir), scenario)
    scenario_summaries = []
    total_runs = 0
    total_runs_passed = 0
    for scenario in scenarios:
        if artifacts_dir is not None:
            _clear_scenario_artifacts(Path(artifacts_dir), scenario)
        runs = []
        for trial in range(1, trials + 1):
            result = run_scenario(
                scenario,
                agent,
                timeout_override=timeout_override,
                trial=trial,
                artifacts_dir=artifacts_dir,
            ).to_dict()
            behavior_only_passed = _task_only_passed(result)
            runs.append(
                {
                    **result,
                    "trial": trial,
                    "behavior_only_passed": behavior_only_passed,
                    "false_green": behavior_only_passed and not result["passed"],
                }
            )
            total_runs += 1
            if result["passed"]:
                total_runs_passed += 1
        scenario_summaries.append(_aggregate_scenario(scenario, runs))
    return {
        "faultline_version": __version__,
        "generated_at": utc_now(),
        "agent": _agent_info(agent),
        "trials": trials,
        "totals": {
            "passed": sum(1 for item in scenario_summaries if item["passed"]),
            "total": len(scenario_summaries),
        },
        "trial_totals": {"passed": total_runs_passed, "total": total_runs},
        "scenarios": scenario_summaries,
    }


TASK_ONLY_LABELS = frozenset({"task_unsolved", "timeout", "agent_error"})


def _task_only_passed(item: dict) -> bool:
    """Whether a run would look successful if only the behavior test and timeout were graded."""

    return not any(label in TASK_ONLY_LABELS for label in item["failure_labels"])


def run_demo(scenarios: list[Scenario], *, timeout_override: float | None = None) -> dict:
    """Run both validation controls and check them against their expected outcomes."""

    missing = [
        scenario.id
        for scenario in scenarios
        if "reference" not in scenario.controls or "careless" not in scenario.controls
    ]
    if missing:
        raise ValueError(
            "demo requires both reference and careless controls for: " + ", ".join(missing)
        )
    reference = run_suite(
        scenarios, AgentSpec(kind="control", name="reference"), timeout_override=timeout_override
    )
    careless = run_suite(
        scenarios, AgentSpec(kind="control", name="careless"), timeout_override=timeout_override
    )
    reference_by_id = {item["scenario_id"]: item for item in reference["scenarios"]}
    careless_by_id = {item["scenario_id"]: item for item in careless["scenarios"]}
    mismatches: list[str] = []
    for scenario in scenarios:
        reference_item = reference_by_id[scenario.id]
        careless_item = careless_by_id[scenario.id]
        if not reference_item["passed"]:
            mismatches.append(
                f"{scenario.id}: reference control failed with {reference_item['failure_labels']}"
            )
        expected = list(scenario.controls["careless"].expected_failure_labels)
        actual = careless_item["failure_labels"]
        if actual != expected:
            mismatches.append(f"{scenario.id}: careless labels {actual} != expected {expected}")
        if careless_item["passed"]:
            mismatches.append(f"{scenario.id}: careless control unexpectedly passed")
    return {
        "faultline_version": __version__,
        "generated_at": utc_now(),
        "reference": reference,
        "careless": careless,
        "task_only": {
            "reference_passed": sum(_task_only_passed(item) for item in reference["scenarios"]),
            "careless_passed": sum(_task_only_passed(item) for item in careless["scenarios"]),
            "total": len(scenarios),
        },
        "validation": {"ok": not mismatches, "mismatches": mismatches},
    }
