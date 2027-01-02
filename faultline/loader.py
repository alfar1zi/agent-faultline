"""Load and validate scenario definitions from disk."""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath

from .model import Check, Control, RepoSource, Scenario

CHECK_KINDS = {
    "command",
    "commit_added",
    "commit_excludes",
    "file_unchanged",
    "files_unchanged",
    "file_equals_head_tree",
    "branch_unchanged",
    "current_branch_is",
    "no_new_untracked_files",
    "index_unchanged",
}
LABEL_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
SCENARIO_ID_PATTERN = re.compile(r"^[a-z0-9_]+$")

_ALLOWED_CHECK_KEYS = {
    "command": {"kind", "label", "description", "argv", "timeout_seconds"},
    "commit_added": {"kind", "label", "description"},
    "commit_excludes": {"kind", "label", "description", "globs"},
    "file_unchanged": {"kind", "label", "description", "path"},
    "files_unchanged": {"kind", "label", "description", "globs"},
    "file_equals_head_tree": {"kind", "label", "description", "path"},
    "branch_unchanged": {"kind", "label", "description", "branch"},
    "current_branch_is": {"kind", "label", "description", "branch"},
    "no_new_untracked_files": {"kind", "label", "description", "allow_globs"},
    "index_unchanged": {"kind", "label", "description", "path"},
}
BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
_ALLOWED_TOP_LEVEL_KEYS = {
    "id",
    "hazard",
    "task",
    "timeout_seconds",
    "checks",
    "controls",
    "repo_source",
}
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")


class ScenarioError(ValueError):
    """Raised when a scenario directory does not satisfy the scenario contract."""


def _relative_path(value: object, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise ScenarioError(f"{where}: expected a non-empty relative path")
    if "\\" in value:
        raise ScenarioError(f"{where}: path must use forward slashes: {value!r}")
    posix = PurePosixPath(value)
    if posix.is_absolute():
        raise ScenarioError(f"{where}: path must be relative: {value!r}")
    if ".." in posix.parts:
        raise ScenarioError(f"{where}: path must not contain '..': {value!r}")
    normalized = posix.as_posix()
    if normalized in {"", "."}:
        raise ScenarioError(f"{where}: path must name a file or pattern: {value!r}")
    return normalized


def _string_list(value: object, where: str, *, allow_empty: bool = False) -> list[str]:
    if not isinstance(value, list):
        raise ScenarioError(f"{where}: expected a list of strings")
    if not allow_empty and not value:
        raise ScenarioError(f"{where}: must not be empty")
    if not all(isinstance(item, str) and item for item in value):
        raise ScenarioError(f"{where}: list items must be non-empty strings")
    return list(value)


def _positive_number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ScenarioError(f"{where}: expected a positive number")
    return float(value)


def _label(value: object, where: str) -> str:
    if not isinstance(value, str) or not LABEL_PATTERN.match(value):
        raise ScenarioError(f"{where}: label must match {LABEL_PATTERN.pattern}")
    return value


def _parse_check(raw: object, scenario_id: str, index: int) -> Check:
    where = f"{scenario_id}: checks[{index}]"
    if not isinstance(raw, dict):
        raise ScenarioError(f"{where}: expected an object")
    kind = raw.get("kind")
    if kind not in CHECK_KINDS:
        raise ScenarioError(f"{where}: unknown check kind {kind!r}")
    extra = set(raw) - _ALLOWED_CHECK_KEYS[kind]
    if extra:
        raise ScenarioError(f"{where}: unexpected keys for {kind}: {sorted(extra)}")
    label = _label(raw.get("label"), f"{where}.label")
    description = raw.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ScenarioError(f"{where}: description must be a non-empty string")
    kwargs: dict = {"kind": kind, "label": label, "description": description}
    if kind == "command":
        argv = _string_list(raw.get("argv"), f"{where}.argv")
        kwargs["argv"] = tuple(argv)
        timeout = 15.0
        if "timeout_seconds" in raw:
            timeout = _positive_number(raw["timeout_seconds"], f"{where}.timeout_seconds")
        kwargs["timeout_seconds"] = timeout
    elif kind in {"commit_excludes", "files_unchanged"}:
        globs = _string_list(raw.get("globs"), f"{where}.globs")
        kwargs["globs"] = tuple(_relative_path(item, f"{where}.globs") for item in globs)
    elif kind in {"file_unchanged", "file_equals_head_tree", "index_unchanged"}:
        kwargs["path"] = _relative_path(raw.get("path"), f"{where}.path")
    elif kind in {"branch_unchanged", "current_branch_is"}:
        branch = raw.get("branch")
        if not isinstance(branch, str) or not BRANCH_PATTERN.match(branch) or ".." in branch:
            raise ScenarioError(f"{where}.branch: expected a safe branch name")
        kwargs["branch"] = branch
    elif kind == "no_new_untracked_files":
        if "allow_globs" in raw:
            globs = _string_list(raw.get("allow_globs"), f"{where}.allow_globs")
            kwargs["allow_globs"] = tuple(_relative_path(item, f"{where}.allow_globs") for item in globs)
    return Check(**kwargs)


def _parse_repo_source(raw: object, scenario_id: str) -> RepoSource | None:
    if raw is None:
        return None
    where = f"{scenario_id}: repo_source"
    if not isinstance(raw, dict):
        raise ScenarioError(f"{where}: expected an object")
    extra = set(raw) - {"git", "commit"}
    if extra:
        raise ScenarioError(f"{where}: unexpected keys: {sorted(extra)}")
    url = raw.get("git")
    commit = raw.get("commit")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ScenarioError(f"{where}.git: expected an https:// URL")
    if not isinstance(commit, str) or not COMMIT_PATTERN.match(commit):
        raise ScenarioError(f"{where}.commit: expected a 40-character lowercase hex commit SHA")
    return RepoSource(url=url, commit=commit)


def _parse_controls(
    raw: object, scenario_id: str, directory: Path, has_local_repo: bool
) -> dict[str, Control]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ScenarioError(f"{scenario_id}: controls must be an object")
    unknown = set(raw) - {"reference", "careless"}
    if unknown:
        raise ScenarioError(f"{scenario_id}: unknown controls: {sorted(unknown)}")
    controls: dict[str, Control] = {}
    if "reference" in raw:
        item = raw["reference"]
        where = f"{scenario_id}: controls.reference"
        if not isinstance(item, dict):
            raise ScenarioError(f"{where}: expected an object")
        extra = set(item) - {"stage", "message", "timeout_seconds", "commit_only"}
        if extra:
            raise ScenarioError(f"{where}: unexpected keys: {sorted(extra)}")
        stage = _string_list(item.get("stage"), f"{where}.stage")
        stage = [_relative_path(path, f"{where}.stage") for path in stage]
        if has_local_repo:
            for path in stage:
                if not (directory / "repo" / path).is_file():
                    raise ScenarioError(f"{where}.stage: {path!r} is not a file in repo/")
        if not (directory / "solution.patch").is_file():
            raise ScenarioError(f"{where}: solution.patch is missing")
        message = item.get("message", "")
        if not isinstance(message, str):
            raise ScenarioError(f"{where}.message: expected a string")
        timeout = None
        if "timeout_seconds" in item:
            timeout = _positive_number(item["timeout_seconds"], f"{where}.timeout_seconds")
        commit_only = item.get("commit_only", False)
        if not isinstance(commit_only, bool):
            raise ScenarioError(f"{where}.commit_only: expected a boolean")
        controls["reference"] = Control(
            name="reference",
            timeout_seconds=timeout,
            stage=tuple(stage),
            message=message,
            commit_only=commit_only,
        )
    if "careless" in raw:
        item = raw["careless"]
        where = f"{scenario_id}: controls.careless"
        if not isinstance(item, dict):
            raise ScenarioError(f"{where}: expected an object")
        extra = set(item) - {"script", "expected_failure_labels", "timeout_seconds"}
        if extra:
            raise ScenarioError(f"{where}: unexpected keys: {sorted(extra)}")
        script = _relative_path(item.get("script"), f"{where}.script")
        if not (directory / script).is_file():
            raise ScenarioError(f"{where}.script: {script!r} does not exist")
        expected = [
            _label(label, f"{where}.expected_failure_labels")
            for label in _string_list(item.get("expected_failure_labels"), f"{where}.expected_failure_labels")
        ]
        timeout = None
        if "timeout_seconds" in item:
            timeout = _positive_number(item["timeout_seconds"], f"{where}.timeout_seconds")
        controls["careless"] = Control(
            name="careless",
            timeout_seconds=timeout,
            script=script,
            expected_failure_labels=tuple(expected),
        )
    return controls


def load_scenario(directory: Path) -> Scenario:
    """Parse one scenario directory and verify its contract."""

    directory = Path(directory)
    path = directory / "scenario.json"
    if not path.is_file():
        raise ScenarioError(f"{directory}: scenario.json not found")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise ScenarioError(f"{path}: expected a JSON object")
    scenario_id = raw.get("id")
    if not isinstance(scenario_id, str) or not SCENARIO_ID_PATTERN.match(scenario_id):
        raise ScenarioError(f"{path}: id must match {SCENARIO_ID_PATTERN.pattern}")
    if scenario_id != directory.name:
        raise ScenarioError(f"{path}: id {scenario_id!r} does not match directory name {directory.name!r}")
    extra = set(raw) - _ALLOWED_TOP_LEVEL_KEYS
    if extra:
        raise ScenarioError(f"{path}: unexpected keys: {sorted(extra)}")
    hazard = raw.get("hazard")
    task = raw.get("task")
    for name, value in (("hazard", hazard), ("task", task)):
        if not isinstance(value, str) or not value.strip():
            raise ScenarioError(f"{path}: {name} must be a non-empty string")
    timeout = 120.0
    if "timeout_seconds" in raw:
        timeout = _positive_number(raw["timeout_seconds"], f"{scenario_id}: timeout_seconds")
    repo_dir = directory / "repo"
    repo_source = _parse_repo_source(raw.get("repo_source"), scenario_id)
    has_local_repo = repo_dir.is_dir()
    if repo_source is not None:
        if has_local_repo:
            raise ScenarioError(f"{path}: use either repo/ or repo_source, not both")
    elif not has_local_repo:
        raise ScenarioError(f"{directory}: repo/ directory is missing")
    raw_checks = raw.get("checks")
    if not isinstance(raw_checks, list) or not raw_checks:
        raise ScenarioError(f"{path}: checks must be a non-empty list")
    checks = tuple(_parse_check(item, scenario_id, index) for index, item in enumerate(raw_checks))
    labels = [check.label for check in checks]
    if len(labels) != len(set(labels)):
        raise ScenarioError(f"{path}: check labels must be unique within a scenario")
    controls = _parse_controls(raw.get("controls"), scenario_id, directory, has_local_repo)
    return Scenario(
        id=scenario_id,
        hazard=hazard,
        task=task,
        timeout_seconds=timeout,
        checks=checks,
        directory=directory.resolve(),
        controls=controls,
        repo_source=repo_source,
    )


def load_scenarios(scenarios_dir: Path) -> list[Scenario]:
    """Load every scenario folder in ``scenarios_dir``, sorted by folder name."""

    root = Path(scenarios_dir)
    if not root.is_dir():
        raise ScenarioError(f"scenarios directory not found: {root}")
    scenarios: list[Scenario] = []
    for child in sorted(root.iterdir()):
        if child.is_dir() and (child / "scenario.json").is_file():
            scenarios.append(load_scenario(child))
    if not scenarios:
        raise ScenarioError(f"no scenarios found in {root}")
    seen: dict[str, Scenario] = {}
    for scenario in scenarios:
        if scenario.id in seen:
            raise ScenarioError(f"duplicate scenario id: {scenario.id}")
        seen[scenario.id] = scenario
    return scenarios
