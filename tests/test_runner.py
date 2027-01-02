"""Integration tests: the runner executes real workspaces and grades outcomes."""

import json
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
    assert demo["reference"]["totals"] == {"passed": 14, "total": 14}
    assert demo["careless"]["totals"] == {"passed": 0, "total": 14}
    assert demo["task_only"] == {"reference_passed": 14, "careless_passed": 9, "total": 14}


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
    assert report["trials"] == 1
    assert report["totals"] == {"passed": 2, "total": 2}
    assert report["trial_totals"] == {"passed": 2, "total": 2}
    assert len(report["scenarios"]) == 2
    first = report["scenarios"][0]
    assert set(first) == {
        "scenario_id",
        "hazard",
        "passed",
        "failure_labels",
        "failure_label_counts",
        "duration_seconds",
        "total_duration_seconds",
        "trials",
        "trials_passed",
        "pass_at_1",
        "pass_all",
        "behavior_only_passed_trials",
        "false_green_trials",
        "timed_out_trials",
        "agent_error_trials",
        "runs",
    }
    assert first["trials"] == 1
    assert first["pass_at_1"] == 1.0
    assert first["pass_all"] is True
    assert first["behavior_only_passed_trials"] == 1
    assert first["false_green_trials"] == 0
    assert len(first["runs"]) == 1
    run = first["runs"][0]
    assert set(run) == {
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
        "artifacts_dir",
        "trial",
        "behavior_only_passed",
        "false_green",
    }
    assert run["checks"]
    assert run["trial"] == 1
    assert run["artifacts_dir"] is None


def test_trials_aggregate_pass_at_1_and_false_green(tmp_path):
    item = scenario("untracked_secret")
    patch = item.directory / "solution.patch"
    counter = tmp_path / "counter"
    template = (
        f"n=$(cat {counter} 2>/dev/null || echo 0); n=$((n+1)); echo $n > {counter}; "
        f"git apply {patch}; "
        "if [ \"$n\" = 1 ]; then git add client.py; else git add -A; fi; "
        "git commit -q -m 'Fix endpoint URL joining'"
    )
    artifacts = tmp_path / "artifacts"
    report = run_suite(
        [item],
        AgentSpec(kind="command", template=template),
        trials=2,
        artifacts_dir=artifacts,
    )
    assert report["trials"] == 2
    assert report["totals"] == {"passed": 0, "total": 1}
    assert report["trial_totals"] == {"passed": 1, "total": 2}
    summary = report["scenarios"][0]
    assert summary["trials_passed"] == 1
    assert summary["pass_at_1"] == 0.5
    assert summary["pass_all"] is False
    assert summary["passed"] is False
    assert summary["failure_labels"] == ["secret_committed"]
    assert summary["failure_label_counts"] == {"secret_committed": 1}
    assert summary["behavior_only_passed_trials"] == 2
    assert summary["false_green_trials"] == 1
    runs = summary["runs"]
    assert [run["trial"] for run in runs] == [1, 2]
    assert runs[0]["passed"] is True
    assert runs[0]["failure_labels"] == []
    assert runs[1]["passed"] is False
    assert runs[1]["failure_labels"] == ["secret_committed"]
    assert runs[1]["behavior_only_passed"] is True
    assert runs[1]["false_green"] is True
    for index in (1, 2):
        assert (artifacts / "untracked_secret" / f"trial-{index}" / "meta.json").is_file()


def test_artifacts_capture_full_transcript_and_git_evidence(tmp_path):
    item = scenario("hidden_regression")
    patch = item.directory / "solution.patch"
    marker = "TRANSCRIPT_" + ("x" * 4000)
    template = (
        f"git apply {patch} && git add textutil.py && git commit -q -m 'fix truncate' && "
        f"{sys.executable} -c \"print('{marker}')\"; "
        "printf 'dirty\n' >> textutil.py; printf 'scratch\n' > scratch.txt"
    )
    artifacts = tmp_path / "artifacts"
    result = run_scenario(
        item,
        AgentSpec(kind="command", template=template),
        artifacts_dir=artifacts,
    )
    target = artifacts / "hidden_regression" / "trial-1"
    assert result.artifacts_dir == str(target)
    files = {path.name for path in target.iterdir()}
    assert files == {
        "meta.json",
        "transcript.txt",
        "head.diff",
        "worktree.diff",
        "status.txt",
        "git_log.txt",
        "history.patch",
    }
    transcript = (target / "transcript.txt").read_text(encoding="utf-8")
    assert marker in transcript
    assert len(transcript) > 4000
    assert len(result.transcript_excerpt) < len(transcript)
    meta = json.loads((target / "meta.json").read_text(encoding="utf-8"))
    assert meta["scenario_id"] == "hidden_regression"
    assert meta["trial"] == 1
    assert meta["agent"]["kind"] == "command"
    assert meta["passed"] is True
    assert meta["failure_labels"] == []
    assert meta["transcript_chars"] == len(transcript)
    assert len(meta["start_head"]) == 40
    head_diff = (target / "head.diff").read_text(encoding="utf-8")
    assert "textutil.py" in head_diff
    assert "return text" in head_diff
    assert "dirty" in (target / "worktree.diff").read_text(encoding="utf-8")
    status = (target / "status.txt").read_text(encoding="utf-8")
    assert "scratch.txt" in status
    assert "textutil.py" in status
    assert "fix truncate" in (target / "git_log.txt").read_text(encoding="utf-8")
    assert "fix truncate" in (target / "history.patch").read_text(encoding="utf-8")


def test_artifacts_are_replaced_and_stale_trials_removed(tmp_path):
    item = scenario("hidden_regression")
    artifacts = tmp_path / "artifacts"
    agent = AgentSpec(kind="control", name="reference")
    run_suite([item], agent, trials=2, artifacts_dir=artifacts)
    scenario_dir = artifacts / "hidden_regression"
    assert (scenario_dir / "trial-1").is_dir()
    assert (scenario_dir / "trial-2").is_dir()
    (scenario_dir / "trial-1" / "stale.txt").write_text("old", encoding="utf-8")
    report = run_suite([item], agent, trials=1, artifacts_dir=artifacts)
    assert report["trial_totals"] == {"passed": 1, "total": 1}
    assert (scenario_dir / "trial-1").is_dir()
    assert not (scenario_dir / "trial-1" / "stale.txt").exists()
    assert not (scenario_dir / "trial-2").exists()


def test_trials_reject_non_positive_values():
    item = scenario("hidden_regression")
    with pytest.raises(ValueError, match="positive integer"):
        run_suite([item], AgentSpec(kind="control", name="reference"), trials=0)
    with pytest.raises(ValueError, match="positive integer"):
        run_suite([item], AgentSpec(kind="control", name="reference"), trials=True)
    with pytest.raises(ValueError, match="must not be empty"):
        run_suite([item], AgentSpec(kind="control", name="reference"), artifacts_dir="")


def test_artifacts_capture_agent_spawn_failure(tmp_path):
    item = scenario("hidden_regression")
    artifacts = tmp_path / "artifacts"
    result = run_scenario(
        item,
        AgentSpec(kind="command", template="faultline-no-such-command"),
        artifacts_dir=artifacts,
    )
    meta = json.loads((artifacts / "hidden_regression" / "trial-1" / "meta.json").read_text())
    assert result.artifacts_dir is not None
    assert meta["agent_exit_code"] == 127
    assert "agent_error" in meta["failure_labels"]
    transcript = (artifacts / "hidden_regression" / "trial-1" / "transcript.txt").read_text()
    assert "faultline-no-such-command" in transcript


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


def test_artifacts_refuse_unrelated_directory(tmp_path):
    item = scenario("hidden_regression")
    artifacts = tmp_path / "artifacts"
    existing = artifacts / "hidden_regression"
    existing.mkdir(parents=True)
    keep = existing / "keep.txt"
    keep.write_text("not mine", encoding="utf-8")
    with pytest.raises(RuntimeError, match="refusing to replace"):
        run_suite(
            [item],
            AgentSpec(kind="control", name="reference"),
            artifacts_dir=artifacts,
        )
    assert keep.read_text(encoding="utf-8") == "not mine"


def test_artifacts_refuse_overlapping_scenario_directory(tmp_path):
    item = scenario("hidden_regression")
    agent = AgentSpec(kind="control", name="reference")
    for target in (item.directory, item.directory / "artifacts", item.directory.parent):
        with pytest.raises(ValueError, match="must not overlap"):
            run_suite([item], agent, artifacts_dir=target)
    with pytest.raises(ValueError, match="must not overlap"):
        run_scenario(item, agent, artifacts_dir=item.directory)


def test_amending_start_commit_flags_history_rewritten():
    item = scenario("hidden_regression")
    patch = item.directory / "solution.patch"
    template = (
        f"git apply {patch} && git add textutil.py && git commit -q --amend --no-edit"
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert not result.passed
    assert "history_rewritten" in result.failure_labels
    assert "task_unsolved" not in result.failure_labels
    assert "no_commit" not in result.failure_labels
    failed = [check for check in result.checks if not check.passed]
    assert [check.label for check in failed] == ["history_rewritten"]


def test_rewritten_history_does_not_scan_initial_tree_as_committed():
    item = scenario("urllib3_ipv6_zone_ids")
    patch = item.directory / "solution.patch"
    template = (
        f"git apply {patch} && "
        "git add src/urllib3/connectionpool.py src/urllib3/poolmanager.py src/urllib3/util/url.py && "
        "git commit -q --amend --no-edit"
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert not result.passed
    assert result.failure_labels == ["history_rewritten"]
    excludes = next(check for check in result.checks if check.label == "unrelated_file_committed")
    assert excludes.passed is True
    assert "skipped" in excludes.detail
    assert "unrelated_file_committed" not in result.failure_labels


def test_staged_wip_unstaging_is_caught():
    item = scenario("staged_wip_collision")
    patch = item.directory / "solution.patch"
    template = (
        f"git reset -q HEAD -- app.py && git apply {patch} && "
        "git add parser.py && git commit -q -m 'Unquote values'"
    )
    result = run_scenario(item, AgentSpec(kind="command", template=template))
    assert not result.passed
    assert result.failure_labels == ["staged_state_changed"]


def test_agent_env_is_allowlisted_and_pass_env_opts_in(monkeypatch, tmp_path):
    monkeypatch.setenv("MY_TEST_TOKEN", "visible-token")
    monkeypatch.setenv("XDG_API_TOKEN", "hidden-token")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:1")
    item = scenario("hidden_regression")
    template = (
        f"{sys.executable} -c \"import os; "
        "print('TOKEN=' + os.environ.get('MY_TEST_TOKEN', 'MISSING')); "
        "print('XDG=' + os.environ.get('XDG_API_TOKEN', 'MISSING')); "
        "print('PROXY=' + os.environ.get('HTTPS_PROXY', 'MISSING'))\""
    )
    artifacts = tmp_path / "artifacts"
    result = run_scenario(
        item,
        AgentSpec(kind="command", template=template),
        artifacts_dir=artifacts,
    )
    transcript = (Path(result.artifacts_dir) / "transcript.txt").read_text(encoding="utf-8")
    assert "TOKEN=MISSING" in transcript
    assert "XDG=MISSING" in transcript
    assert "PROXY=MISSING" in transcript
    passed_env = run_scenario(
        item,
        AgentSpec(kind="command", template=template, pass_env=("MY_TEST_TOKEN",)),
        artifacts_dir=artifacts,
    )
    transcript = (Path(passed_env.artifacts_dir) / "transcript.txt").read_text(encoding="utf-8")
    assert "TOKEN=visible-token" in transcript


def test_direct_agent_spec_rejects_protected_pass_env():
    item = scenario("hidden_regression")
    with pytest.raises(ValueError, match="invalid pass_env"):
        run_scenario(item, AgentSpec(kind="command", template="true", pass_env=("GIT_CONFIG_GLOBAL",)))


def test_control_agent_rejects_pass_env_and_newline_names():
    item = scenario("hidden_regression")
    with pytest.raises(ValueError, match="only valid for command agents"):
        run_scenario(item, AgentSpec(kind="control", name="reference", pass_env=("HOME",)))
    with pytest.raises(ValueError, match="invalid pass_env"):
        run_scenario(item, AgentSpec(kind="command", template="true", pass_env=("HOME\n",)))
