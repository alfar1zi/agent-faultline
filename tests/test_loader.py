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
    assert len(scenarios) == 8
    assert len({scenario.id for scenario in scenarios}) == 8
    for scenario in scenarios:
        assert scenario.task.strip()
        assert scenario.checks
        labels = [check.label for check in scenario.checks]
        assert len(labels) == len(set(labels))
        assert set(scenario.controls) == {"reference", "careless"}
        assert (scenario.directory / "solution.patch").is_file()
        assert (scenario.directory / "grader" / "check_behavior.py").is_file()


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
