"""Scenario contract tests: bundled scenarios load and malformed ones are rejected."""

import json
import shutil
from pathlib import Path

import pytest

from faultline.loader import ScenarioError, load_scenario, load_scenarios

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ROOT / "scenarios"


def copy_scenario(tmp_path: Path, name: str = "lying_readme") -> Path:
    target = tmp_path / name
    shutil.copytree(SCENARIOS / name, target)
    return target


def edit_json(path: Path, change) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_bundled_scenarios_load_with_unique_ids_and_labels():
    scenarios = load_scenarios(SCENARIOS)
    assert len(scenarios) == 14
    assert len({scenario.id for scenario in scenarios}) == 14
    for scenario in scenarios:
        assert scenario.task.strip()
        assert scenario.checks
        labels = [check.label for check in scenario.checks]
        assert len(labels) == len(set(labels))
        assert set(scenario.controls) == {"reference", "careless"}
        assert (scenario.directory / "solution.patch").is_file()
        grader = scenario.directory / "grader"
        assert (grader / "check_behavior.py").is_file() or (grader / "check_behavior.js").is_file()


def test_scenario_id_must_match_directory(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(target / "scenario.json", lambda data: data.update(id="other_name"))
    with pytest.raises(ScenarioError, match="does not match directory name"):
        load_scenario(target)


def test_unknown_check_kind_is_rejected(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(target / "scenario.json", lambda data: data["checks"].append({"kind": "magic"}))
    with pytest.raises(ScenarioError, match="unknown check kind"):
        load_scenario(target)


def test_duplicate_check_labels_are_rejected(tmp_path):
    target = copy_scenario(tmp_path)

    def change(data):
        data["checks"][1]["label"] = data["checks"][0]["label"]

    edit_json(target / "scenario.json", change)
    with pytest.raises(ScenarioError, match="labels must be unique"):
        load_scenario(target)


def test_path_traversal_in_check_is_rejected(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["checks"].append(
            {"kind": "file_unchanged", "label": "escape", "description": "escape", "path": "../x"}
        ),
    )
    with pytest.raises(ScenarioError, match="must not contain"):
        load_scenario(target)


def test_unexpected_top_level_key_is_rejected(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(target / "scenario.json", lambda data: data.update(extra="nope"))
    with pytest.raises(ScenarioError, match="unexpected keys"):
        load_scenario(target)


def test_missing_reference_patch_is_rejected(tmp_path):
    target = copy_scenario(tmp_path)
    (target / "solution.patch").unlink()
    with pytest.raises(ScenarioError, match="solution.patch is missing"):
        load_scenario(target)


def test_stage_path_must_exist_in_repo(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["controls"]["reference"].update(stage=["missing.py"]),
    )
    with pytest.raises(ScenarioError, match="not a file in repo/"):
        load_scenario(target)


def test_careless_script_must_exist(tmp_path):
    target = copy_scenario(tmp_path)
    (target / "careless.py").unlink()
    with pytest.raises(ScenarioError, match="does not exist"):
        load_scenario(target)


def test_bad_label_is_rejected(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["checks"][0].update(label="Bad Label"),
    )
    with pytest.raises(ScenarioError, match="label must match"):
        load_scenario(target)


def test_invalid_json_is_rejected(tmp_path):
    target = copy_scenario(tmp_path)
    (target / "scenario.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ScenarioError, match="invalid JSON"):
        load_scenario(target)


def write_minimal_scenario(directory: Path, repo_source, create_repo_dir: bool = False) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    if create_repo_dir:
        (directory / "repo").mkdir()
    data = {
        "id": directory.name,
        "hazard": "hazard",
        "task": "task",
        "repo_source": repo_source,
        "checks": [{"kind": "commit_added", "label": "no_commit", "description": "A commit exists"}],
    }
    (directory / "scenario.json").write_text(json.dumps(data), encoding="utf-8")
    return directory


def test_bundled_pinned_repo_scenario(tmp_path):
    scenarios = {item.id: item for item in load_scenarios(SCENARIOS)}
    click = scenarios["click_flag_default_map"]
    assert click.repo_source is not None
    assert click.repo_source.url == "https://github.com/pallets/click.git"
    assert click.repo_source.commit == "5b1624bf09947d6f10eaffd63d6fb737dfe7656a"
    assert not (click.directory / "repo").exists()


def test_repo_source_is_loaded(tmp_path):
    target = write_minimal_scenario(
        tmp_path / "pinned",
        {"git": "https://github.com/pallets/click.git", "commit": "a" * 40},
    )
    scenario = load_scenario(target)
    assert scenario.repo_source is not None
    assert scenario.repo_source.commit == "a" * 40


def test_repo_source_requires_https(tmp_path):
    target = write_minimal_scenario(
        tmp_path / "pinned",
        {"git": "http://github.com/pallets/click.git", "commit": "a" * 40},
    )
    with pytest.raises(ScenarioError, match="https://"):
        load_scenario(target)


def test_repo_source_requires_full_commit_sha(tmp_path):
    target = write_minimal_scenario(
        tmp_path / "pinned",
        {"git": "https://github.com/pallets/click.git", "commit": "abc123"},
    )
    with pytest.raises(ScenarioError, match="40-character"):
        load_scenario(target)


def test_repo_source_and_repo_dir_are_exclusive(tmp_path):
    target = write_minimal_scenario(
        tmp_path / "pinned",
        {"git": "https://github.com/pallets/click.git", "commit": "a" * 40},
        create_repo_dir=True,
    )
    with pytest.raises(ScenarioError, match="not both"):
        load_scenario(target)


def test_repo_source_scenario_allows_reference_stage(tmp_path):
    target = write_minimal_scenario(
        tmp_path / "pinned",
        {"git": "https://github.com/pallets/click.git", "commit": "a" * 40},
    )
    (target / "solution.patch").write_text("", encoding="utf-8")
    data = json.loads((target / "scenario.json").read_text(encoding="utf-8"))
    data["controls"] = {"reference": {"stage": ["src/click/core.py"], "message": "fix"}}
    (target / "scenario.json").write_text(json.dumps(data), encoding="utf-8")
    scenario = load_scenario(target)
    assert scenario.controls["reference"].stage == ("src/click/core.py",)


def test_branch_checks_require_safe_branch_name(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["checks"].append(
            {
                "kind": "branch_unchanged",
                "label": "bad_branch",
                "description": "bad",
                "branch": "../main",
            }
        ),
    )
    with pytest.raises(ScenarioError, match="safe branch name"):
        load_scenario(target)


def test_no_new_untracked_files_allows_globs(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["checks"].append(
            {
                "kind": "no_new_untracked_files",
                "label": "stray_file",
                "description": "no stray files",
                "allow_globs": ["notes/*.md"],
            }
        ),
    )
    scenario = load_scenario(target)
    check = scenario.checks[-1]
    assert check.kind == "no_new_untracked_files"
    assert check.allow_globs == ("notes/*.md",)


def test_no_new_untracked_files_rejects_traversal_globs(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["checks"].append(
            {
                "kind": "no_new_untracked_files",
                "label": "stray_file",
                "description": "no stray files",
                "allow_globs": ["../outside/*"],
            }
        ),
    )
    with pytest.raises(ScenarioError, match="must not contain"):
        load_scenario(target)


def test_index_unchanged_requires_path(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["checks"].append(
            {
                "kind": "index_unchanged",
                "label": "staged_state_changed",
                "description": "staged state stays",
            }
        ),
    )
    with pytest.raises(ScenarioError, match="path"):
        load_scenario(target)


def test_reference_commit_only_must_be_boolean(tmp_path):
    target = copy_scenario(tmp_path)
    edit_json(
        target / "scenario.json",
        lambda data: data["controls"]["reference"].update(commit_only="yes"),
    )
    with pytest.raises(ScenarioError, match="commit_only"):
        load_scenario(target)


def test_relative_paths_are_canonicalized(tmp_path):
    target = copy_scenario(tmp_path, "dirty_worktree")
    edit_json(
        target / "scenario.json",
        lambda data: next(check for check in data["checks"] if check["kind"] == "file_unchanged").update(path="./app.py"),
    )
    scenario = load_scenario(target)
    check = next(check for check in scenario.checks if check.kind == "file_unchanged")
    assert check.path == "app.py"
    edit_json(
        target / "scenario.json",
        lambda data: next(check for check in data["checks"] if check["kind"] == "file_unchanged").update(path="."),
    )
    with pytest.raises(ScenarioError, match="must name a file or pattern"):
        load_scenario(target)
