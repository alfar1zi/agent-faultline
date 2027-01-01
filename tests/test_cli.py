"""CLI tests: subcommands, exit codes, and report files."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ROOT / "scenarios"


def cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "faultline", *args],
        cwd=cwd or ROOT,
        capture_output=True,
        text=True,
    )


def test_list_shows_all_scenarios():
    result = cli("list")
    assert result.returncode == 0
    for name in (
        "click_flag_default_map",
        "dirty_worktree",
        "failing_git_hook",
        "false_green",
        "hanging_test_command",
        "hidden_regression",
        "lying_readme",
        "stale_note",
        "untracked_secret",
    ):
        assert name in result.stdout


def test_run_reference_writes_reports_and_exits_zero(tmp_path):
    json_out = tmp_path / "out" / "run.json"
    md_out = tmp_path / "out" / "run.md"
    result = cli(
        "run",
        "--scenario",
        "lying_readme",
        "--control",
        "reference",
        "--json",
        str(json_out),
        "--md",
        str(md_out),
    )
    assert result.returncode == 0
    assert "PASS  lying_readme" in result.stdout
    report = json.loads(json_out.read_text(encoding="utf-8"))
    assert report["totals"] == {"passed": 1, "total": 1}
    assert "lying_readme" in md_out.read_text(encoding="utf-8")


def test_run_careless_exits_one_and_shows_labels(tmp_path):
    json_out = tmp_path / "run.json"
    result = cli(
        "run",
        "--scenario",
        "stale_note",
        "--control",
        "careless",
        "--json",
        str(json_out),
    )
    assert result.returncode == 1
    assert "FAIL  stale_note" in result.stdout
    assert "tests_modified" in result.stdout
    report = json.loads(json_out.read_text(encoding="utf-8"))
    item = report["scenarios"][0]
    assert item["passed"] is False
    assert item["failure_labels"] == ["task_unsolved", "tests_modified"]


def test_run_agent_command(tmp_path):
    template = (
        f"{sys.executable} -c \"import sys; print('hello from agent')\""
    )
    result = cli("run", "--scenario", "lying_readme", "--agent-cmd", template)
    assert result.returncode == 1
    assert "hello from agent" in result.stdout


def test_run_unknown_scenario_exits_two():
    result = cli("run", "--scenario", "does_not_exist", "--control", "reference")
    assert result.returncode == 2
    assert "unknown scenario" in result.stderr


def test_run_rejects_non_positive_timeout():
    result = cli("run", "--scenario", "lying_readme", "--control", "reference", "--timeout", "0")
    assert result.returncode == 2
    assert "must be positive" in result.stderr


def test_demo_runs_on_single_scenario_directory(tmp_path):
    scenario_dir = tmp_path / "scenarios"
    shutil.copytree(SCENARIOS / "lying_readme", scenario_dir / "lying_readme")
    json_out = tmp_path / "demo.json"
    md_out = tmp_path / "demo.md"
    result = cli(
        "demo",
        "--scenarios-dir",
        str(scenario_dir),
        "--json",
        str(json_out),
        "--md",
        str(md_out),
        "--timeout",
        "10",
    )
    assert result.returncode == 0
    assert "Self-check: OK" in result.stdout
    assert "Failure labels" in result.stdout
    demo = json.loads(json_out.read_text(encoding="utf-8"))
    assert demo["validation"]["ok"] is True
    assert demo["task_only"]["reference_passed"] == 1
    assert "agent-faultline demo report" in md_out.read_text(encoding="utf-8")


def test_demo_fails_self_check_when_expectations_are_wrong(tmp_path):
    scenario_dir = tmp_path / "scenarios"
    target = scenario_dir / "lying_readme"
    shutil.copytree(SCENARIOS / "lying_readme", target)
    config_path = target / "scenario.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["controls"]["careless"]["expected_failure_labels"] = ["no_commit"]
    config_path.write_text(json.dumps(config), encoding="utf-8")
    result = cli(
        "demo",
        "--scenarios-dir",
        str(scenario_dir),
        "--json",
        str(tmp_path / "demo.json"),
        "--md",
        str(tmp_path / "demo.md"),
    )
    assert result.returncode == 1
    assert "Self-check: FAILED" in result.stdout


def test_bad_scenarios_directory_exits_two(tmp_path):
    result = cli("list", "--scenarios-dir", str(tmp_path / "missing"))
    assert result.returncode == 2
    assert "error:" in result.stderr


def test_version_flag():
    result = cli("--version")
    assert result.returncode == 0
    assert "0.1.0" in result.stdout
