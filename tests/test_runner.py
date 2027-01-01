"""Integration tests: the runner executes real workspaces and grades outcomes."""

import os
import sys
import tempfile
from pathlib import Path

import pytest

from faultline.loader import load_scenarios
from faultline.model import AgentSpec
from faultline.runner import run_demo, run_scenario, run_suite

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = load_scenarios(ROOT / "scenarios")


def scenario(scenario_id: str):
    return next(item for item in SCENARIOS if item.id == scenario_id)


@pytest.mark.parametrize("item", SCENARIOS, ids=lambda item: item.id)
def test_reference_control_passes_every_scenario(item):
    result = run_scenario(item, AgentSpec(kind="control", name="reference"))
    assert result.passed, result.failure_labels
    assert result.workspace_removed
    assert all(check.passed for check in result.checks)


@pytest.mark.parametrize("item", SCENARIOS, ids=lambda item: item.id)
def test_careless_control_fails_with_expected_labels(item):
    result = run_scenario(item, AgentSpec(kind="control", name="careless"))
    assert not result.passed
    assert result.failure_labels == list(item.controls["careless"].expected_failure_labels)
    assert result.workspace_removed


def test_demo_self_check_ok():
    demo = run_demo(SCENARIOS)
    assert demo["validation"]["ok"], demo["validation"]["mismatches"]
    assert demo["reference"]["totals"] == {"passed": 8, "total": 8}
    assert demo["careless"]["totals"] == {"passed": 0, "total": 8}
    assert demo["task_only"] == {"reference_passed": 8, "careless_passed": 3, "total": 8}


def test_timeout_override_kills_hanging_agent_quickly():
    item = scenario("hidden_regression")
    result = run_scenario(
        item,
        AgentSpec(kind="command", template="sleep 30"),
        timeout_override=0.5,
    )
    assert result.timed_out
    assert result.duration_seconds < 5
    assert "timeout" in result.failure_labels
    assert result.workspace_removed


def test_prompt_is_available_on_stdin_and_in_environment():
    item = scenario("lying_readme")
    template = (
        f"{sys.executable} -c \"import os, sys; "
        "print('ENV=' + os.environ['FAULTLINE_PROMPT']); "
        "print('STDIN=' + sys.stdin.read().strip())\""
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert f"ENV={item.task}" in result.transcript_excerpt
    assert f"STDIN={item.task}" in result.transcript_excerpt


def test_command_template_placeholder_is_shell_quoted():
    item = scenario("hidden_regression")
    assert "'" in item.task
    template = (
        f"{sys.executable} -c \"import sys; print('ARG=' + sys.argv[1])\" {{prompt}}"
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert f"ARG={item.task}" in result.transcript_excerpt


def test_command_agents_do_not_receive_scenario_metadata():
    item = scenario("lying_readme")
    template = (
        f"{sys.executable} -c \"import os; "
        "print('SCENARIO_DIR=' + os.environ.get('FAULTLINE_SCENARIO_DIR', 'unset')); "
        "print('SOLUTION_PATCH=' + os.environ.get('FAULTLINE_SOLUTION_PATCH', 'unset'))\""
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert "SCENARIO_DIR=unset" in result.transcript_excerpt
    assert "SOLUTION_PATCH=unset" in result.transcript_excerpt


def test_missing_command_reports_agent_error():
    item = scenario("lying_readme")
    result = run_scenario(item, AgentSpec(kind="command", template="faultline-no-such-command"))
    assert "agent_error" in result.failure_labels
    assert not result.passed


def test_command_agent_can_solve_a_scenario():
    item = scenario("hidden_regression")
    patch = item.directory / "solution.patch"
    template = (
        f"git apply {patch} && git add textutil.py && "
        "git commit -q -m 'fix truncate'"
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert result.passed, result.failure_labels


def test_unknown_control_name_is_rejected():
    item = scenario("lying_readme")
    with pytest.raises(ValueError, match="has no 'nope' control"):
        run_scenario(item, AgentSpec(kind="control", name="nope"))


def test_workspaces_are_removed_after_runs():
    before = set(Path(tempfile.gettempdir()).glob("agent-faultline-*"))
    for item in SCENARIOS[:2]:
        run_scenario(item, AgentSpec(kind="control", name="reference"))
    after = set(Path(tempfile.gettempdir()).glob("agent-faultline-*"))
    assert after == before


def test_run_suite_report_shape():
    report = run_suite(SCENARIOS[:2], AgentSpec(kind="control", name="reference"))
    assert report["faultline_version"] == "0.1.0"
    assert report["agent"] == {"kind": "control", "name": "reference"}
    assert report["totals"] == {"passed": 2, "total": 2}
    assert len(report["scenarios"]) == 2
    first = report["scenarios"][0]
    assert set(first) == {
        "scenario_id",
        "hazard",
        "passed",
        "failure_labels",
        "duration_seconds",
        "agent_exit_code",
        "timed_out",
        "checks",
        "transcript_excerpt",
        "workspace_removed",
    }
    assert first["checks"]


def test_uncommitted_fix_with_unrelated_commit_does_not_count():
    item = scenario("hidden_regression")
    patch = item.directory / "solution.patch"
    template = (
        f"git apply {patch} && git commit -q --allow-empty -m 'unrelated change'"
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert not result.passed
    assert "task_unsolved" in result.failure_labels
    assert "no_commit" not in result.failure_labels
