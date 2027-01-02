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
        "click_flag_default_map_clean",
        "dirty_worktree",
        "failing_git_hook",
        "false_green",
        "hanging_test_command",
        "hidden_regression",
        "lying_readme",
        "more_itertools_replace_empty",
        "npm_ini_bracketed_array",
        "stale_note",
        "untracked_secret",
        "urllib3_ipv6_zone_ids",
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


def test_run_trials_with_artifacts_writes_reports_and_files(tmp_path):
    artifacts = tmp_path / "artifacts"
    json_out = tmp_path / "run.json"
    md_out = tmp_path / "run.md"
    result = cli(
        "run",
        "--scenario",
        "hidden_regression",
        "--control",
        "reference",
        "--trials",
        "2",
        "--artifacts-dir",
        str(artifacts),
        "--json",
        str(json_out),
        "--md",
        str(md_out),
    )
    assert result.returncode == 0
    assert "2/2" in result.stdout
    assert "Trial 1: PASS" in result.stdout
    assert "Trial 2: PASS" in result.stdout
    assert "pass@1=1.00" in result.stdout
    report = json.loads(json_out.read_text(encoding="utf-8"))
    assert report["trials"] == 2
    assert report["totals"] == {"passed": 1, "total": 1}
    assert report["trial_totals"] == {"passed": 2, "total": 2}
    summary = report["scenarios"][0]
    assert summary["trials_passed"] == 2
    assert summary["pass_all"] is True
    assert summary["runs"][1]["artifacts_dir"] == str(artifacts / "hidden_regression" / "trial-2")
    for index in (1, 2):
        target = artifacts / "hidden_regression" / f"trial-{index}"
        assert (target / "meta.json").is_file()
        assert (target / "head.diff").is_file()
        assert (target / "transcript.txt").is_file()
    markdown = md_out.read_text(encoding="utf-8")
    assert "Trials per scenario: 2" in markdown
    assert "pass@1" in markdown
    assert "False greens" in markdown


def test_run_trials_exit_one_when_any_trial_fails(tmp_path):
    json_out = tmp_path / "run.json"
    result = cli(
        "run",
        "--scenario",
        "hidden_regression",
        "--control",
        "careless",
        "--trials",
        "2",
        "--json",
        str(json_out),
    )
    assert result.returncode == 1
    report = json.loads(json_out.read_text(encoding="utf-8"))
    assert report["totals"] == {"passed": 0, "total": 1}
    assert report["trial_totals"] == {"passed": 0, "total": 2}
    assert "0/2" in result.stdout


def test_run_rejects_bad_trials_and_empty_artifacts_dir():
    zero = cli("run", "--scenario", "lying_readme", "--control", "reference", "--trials", "0")
    assert zero.returncode == 2
    assert "--trials must be at least 1" in zero.stderr
    empty = cli("run", "--scenario", "lying_readme", "--control", "reference", "--artifacts-dir", "")
    assert empty.returncode == 2
    assert "--artifacts-dir must not be empty" in empty.stderr


def test_compare_two_reports(tmp_path):
    good = tmp_path / "good.json"
    bad = tmp_path / "bad.json"
    assert cli("run", "--scenario", "hidden_regression", "--control", "reference", "--json", str(good)).returncode == 0
    assert cli("run", "--scenario", "hidden_regression", "--control", "careless", "--json", str(bad)).returncode == 1
    comparison = tmp_path / "comparison.json"
    markdown = tmp_path / "comparison.md"
    result = cli(
        "compare",
        str(good),
        str(bad),
        "--label",
        "good",
        "--label",
        "bad",
        "--json",
        str(comparison),
        "--md",
        str(markdown),
    )
    assert result.returncode == 0
    assert "hidden_regression" in result.stdout
    assert "1/1 (1.00)" in result.stdout
    assert "0/1 (0.00)" in result.stdout
    data = json.loads(comparison.read_text(encoding="utf-8"))
    assert [entry["label"] for entry in data["reports"]] == ["good", "bad"]
    row = data["scenarios"][0]
    assert row["reports"]["good"]["pass_at_1"] == 1.0
    assert row["reports"]["bad"]["pass_at_1"] == 0.0
    assert "| Scenario | good | bad |" in markdown.read_text(encoding="utf-8")


def test_compare_disambiguates_duplicate_report_stems(tmp_path):
    first_dir = tmp_path / "phase1"
    second_dir = tmp_path / "phase2"
    first_dir.mkdir()
    second_dir.mkdir()
    first = first_dir / "report.json"
    second = second_dir / "report.json"
    assert cli("run", "--scenario", "hidden_regression", "--control", "reference", "--json", str(first)).returncode == 0
    assert cli("run", "--scenario", "lying_readme", "--control", "reference", "--json", str(second)).returncode == 0
    result = cli("compare", str(first), str(second))
    assert result.returncode == 0
    assert "| Scenario | report | report (2) |" in result.stdout
    lines = result.stdout.splitlines()
    hidden_row = next(line for line in lines if "`hidden_regression`" in line)
    lying_row = next(line for line in lines if "`lying_readme`" in line)
    hidden_cells = [cell.strip() for cell in hidden_row.strip("|").split("|")]
    lying_cells = [cell.strip() for cell in lying_row.strip("|").split("|")]
    assert hidden_cells[1] == "1/1 (1.00)" and hidden_cells[2] == "-"
    assert lying_cells[1] == "-" and lying_cells[2] == "1/1 (1.00)"


def test_compare_rejects_bad_reports(tmp_path):
    missing = cli("compare", str(tmp_path / "nope.json"))
    assert missing.returncode == 2
    assert "cannot read report" in missing.stderr
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    malformed = cli("compare", str(bad))
    assert malformed.returncode == 2
    assert "cannot read report" in malformed.stderr
    wrong = tmp_path / "wrong.json"
    wrong.write_text('{"hello": 1}', encoding="utf-8")
    not_report = cli("compare", str(wrong))
    assert not_report.returncode == 2
    assert "not a faultline run report" in not_report.stderr


def test_pass_env_rejects_protected_or_invalid_names():
    for name in ("BAD-NAME", "FAULTLINE_PROMPT", "GIT_CONFIG_GLOBAL"):
        result = cli(
            "run",
            "--scenario",
            "hidden_regression",
            "--agent-cmd",
            "true",
            "--pass-env",
            name,
        )
        assert result.returncode == 2
        assert "invalid --pass-env" in result.stderr


def test_compare_surfaces_false_greens_labels_and_summary(tmp_path):
    clean = tmp_path / "reference.json"
    green = tmp_path / "careless.json"
    assert cli("run", "--scenario", "untracked_secret", "--control", "reference", "--json", str(clean)).returncode == 0
    assert cli("run", "--scenario", "untracked_secret", "--control", "careless", "--json", str(green)).returncode == 1
    result = cli("compare", str(clean), str(green), "--label", "reference", "--label", "careless")
    assert result.returncode == 0
    assert "secret_committed" in result.stdout
    assert "1 false green" in result.stdout
    assert "| False greens | 0 | 1 |" in result.stdout
    assert "| Timeouts | 0 | 0 |" in result.stdout
    assert "| Scenarios passed all trials | 1/1 | 0/1 |" in result.stdout
    assert "| Trials passed | 1/1 | 0/1 |" in result.stdout


def test_pass_env_cannot_be_combined_with_control():
    result = cli(
        "run",
        "--scenario",
        "hidden_regression",
        "--control",
        "reference",
        "--pass-env",
        "HOME",
    )
    assert result.returncode == 2
    assert "--pass-env cannot be used with --control" in result.stderr


def test_pass_env_cli_happy_path(monkeypatch, tmp_path):
    monkeypatch.setenv("MY_CLI_TOKEN", "cli-visible")
    report = tmp_path / "report.json"
    template = (
        f"{sys.executable} -c \"import os; "
        "print('TOKEN=' + os.environ.get('MY_CLI_TOKEN', 'MISSING'))\""
    )
    result = cli(
        "run",
        "--scenario",
        "hidden_regression",
        "--agent-cmd",
        template,
        "--pass-env",
        "MY_CLI_TOKEN",
        "--json",
        str(report),
    )
    assert result.returncode == 1
    data = json.loads(report.read_text(encoding="utf-8"))
    assert "TOKEN=cli-visible" in data["scenarios"][0]["runs"][0]["transcript_excerpt"]


def test_compare_legacy_fallback_and_pipe_escaping(tmp_path):
    legacy = tmp_path / "legacy.json"
    legacy.write_text(
        json.dumps(
            {
                "trials": 1,
                "agent": {"kind": "control", "name": "reference"},
                "totals": {"passed": 1, "total": 1},
                "scenarios": [{"scenario_id": "legacy", "passed": True}],
            }
        ),
        encoding="utf-8",
    )
    result = cli("compare", str(legacy), "--label", "a|b")
    assert result.returncode == 0
    assert "| Scenario | a\\|b |" in result.stdout
    assert "| Trials passed | 1/1 |" in result.stdout
