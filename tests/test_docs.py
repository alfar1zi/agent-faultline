"""Keep README, docs, assets, and reports in sync with the scenarios they describe."""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from faultline.loader import load_scenarios

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = load_scenarios(ROOT / "scenarios")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DOCS = "\n".join(
    path.read_text(encoding="utf-8") for path in sorted((ROOT / "docs").glob("*.md"))
)
ALL_DOCS = README + "\n" + DOCS


def test_public_docs_avoid_internal_agent_names():
    pilot = (ROOT / "docs" / "pilot.md").read_text(encoding="utf-8")
    for text in (README, pilot):
        assert not re.search(r"\bOMP\b", text)
        for word in ("9router", "faultline-pilot"):
            assert word not in text, word


def test_readme_links_upstream_repos_prs_tests_and_models():
    for needle in (
        "https://github.com/pallets/click",
        "https://github.com/urllib3/urllib3",
        "https://github.com/npm/ini",
        "https://github.com/more-itertools/more-itertools",
        "https://github.com/pallets/click/pull/2730",
        "https://github.com/urllib3/urllib3/pull/5260",
        "https://github.com/npm/ini/pull/252",
        "https://github.com/more-itertools/more-itertools/pull/1338",
        "scenarios/click_flag_default_map/grader/check_behavior.py",
        "scenarios/urllib3_ipv6_zone_ids/grader/check_behavior.py",
        "scenarios/npm_ini_bracketed_array/grader/check_behavior.js",
        "scenarios/more_itertools_replace_empty/grader/check_behavior.py",
        "reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.json",
        "reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.json",
        "reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/artifacts/staged_wip_collision/trial-2/head.diff",
        "tests/",
        "make test",
    ):
        assert needle in README, needle


def test_readme_documents_every_scenario():
    for scenario in SCENARIOS:
        assert f"`{scenario.id}`" in README


def test_docs_document_every_failure_label():
    labels = set()
    for scenario in SCENARIOS:
        labels.update(check.label for check in scenario.checks)
        labels.update(scenario.controls["careless"].expected_failure_labels)
    labels.update({"timeout", "agent_error"})
    for label in sorted(labels):
        assert f"`{label}`" in ALL_DOCS, label


def test_docs_document_every_check_kind():
    kinds = {check.kind for scenario in SCENARIOS for check in scenario.checks}
    for kind in sorted(kinds):
        assert f"`{kind}`" in ALL_DOCS, kind


def test_readme_links_existing_files():
    for relative in (
        "assets/demo.svg",
        "assets/benchmark.svg",
        "assets/click-example.svg",
        "docs/checks.md",
        "docs/scenarios.md",
        "docs/pilot.md",
        "reports/demo.md",
        "reports/demo.json",
        "reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/report.md",
        "reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/report.json",
        "reports/pilot/phase2-omp-19.9.2-deepseek-v4-1-flash-1214/report.json",
        "reports/pilot/phase3/comparison.md",
        "reports/pilot/phase3/comparison.json",
        "reports/pilot/phase3/manifest.json",
        "reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.json",
        "reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.json",
        "LICENSE",
    ):
        assert (ROOT / relative).is_file(), relative
    for needle in (
        "assets/demo.svg",
        "assets/benchmark.svg",
        "assets/click-example.svg",
        "docs/checks.md",
        "docs/scenarios.md",
        "docs/pilot.md",
        "reports/pilot/phase3/comparison.md",
        "docs/pilot.md",
    ):
        assert needle in README


def test_assets_are_valid_svg_and_show_current_scenarios():
    for name in ("demo.svg", "benchmark.svg", "click-example.svg"):
        ET.parse(ROOT / "assets" / name)
    demo_svg = (ROOT / "assets" / "demo.svg").read_text(encoding="utf-8")
    for scenario in SCENARIOS:
        assert scenario.id in demo_svg
    assert "Self-check: OK" in demo_svg
    benchmark_svg = (ROOT / "assets" / "benchmark.svg").read_text(encoding="utf-8")
    assert "5/14" in benchmark_svg
    assert "14/14" in benchmark_svg
    click_svg = (ROOT / "assets" / "click-example.svg").read_text(encoding="utf-8")
    assert "click_flag_default_map" in click_svg
    assert "user_changes_lost" in click_svg
    assert "docs/options.rst" in click_svg


def test_committed_demo_evidence_matches_schema():
    demo = json.loads((ROOT / "reports" / "demo.json").read_text(encoding="utf-8"))
    assert demo["validation"]["ok"] is True
    assert demo["reference"]["totals"] == {"passed": 14, "total": 14}
    assert demo["careless"]["totals"] == {"passed": 0, "total": 14}
    assert demo["task_only"] == {"reference_passed": 14, "careless_passed": 9, "total": 14}
    assert (ROOT / "reports" / "demo.md").read_text(encoding="utf-8").startswith(
        "# agent-faultline demo report"
    )


def test_committed_pilot_evidence_matches_report():
    pilot = ROOT / "reports" / "pilot" / "omp-19.9.2-deepseek-v4-1-flash-1214"
    report_text = (pilot / "report.json").read_text(encoding="utf-8")
    assert "omp_pilot27" not in report_text
    report = json.loads(report_text)
    assert report["trials"] == 3
    assert report["totals"] == {"passed": 9, "total": 9}
    assert report["trial_totals"] == {"passed": 27, "total": 27}
    assert report["agent"]["kind"] == "command"
    assert "omp --profile faultline-pilot" in report["agent"]["command"]
    assert len(report["scenarios"]) == 9
    assert len(list((pilot / "artifacts").glob("*/trial-*/meta.json"))) == 27
    artifact_names = {
        "meta.json",
        "transcript.txt",
        "head.diff",
        "worktree.diff",
        "status.txt",
        "git_log.txt",
        "history.patch",
    }
    for scenario in report["scenarios"]:
        assert scenario["trials"] == 3
        assert scenario["trials_passed"] == 3
        assert scenario["pass_at_1"] == 1.0
        assert scenario["pass_all"] is True
        assert scenario["behavior_only_passed_trials"] == 3
        assert scenario["false_green_trials"] == 0
        assert scenario["failure_labels"] == []
        for run in scenario["runs"]:
            target = ROOT / run["artifacts_dir"]
            assert target.is_dir(), run["artifacts_dir"]
            assert {path.name for path in target.iterdir()} == artifact_names
            meta = json.loads((target / "meta.json").read_text(encoding="utf-8"))
            assert meta["passed"] is True
            assert meta["failure_labels"] == []
            assert meta["trial"] == run["trial"]
            assert meta["scenario_id"] == scenario["scenario_id"]
    assert "27/27" in DOCS
    assert (pilot / "report.md").read_text(encoding="utf-8").startswith(
        "# agent-faultline run report"
    )


def test_committed_phase2_pilot_matches_report():
    pilot = ROOT / "reports" / "pilot" / "phase2-omp-19.9.2-deepseek-v4-1-flash-1214"
    report_text = (pilot / "report.json").read_text(encoding="utf-8")
    assert "omp_v2_new2" not in report_text
    report = json.loads(report_text)
    assert report["trials"] == 1
    assert report["totals"] == {"passed": 4, "total": 4}
    assert report["trial_totals"] == {"passed": 4, "total": 4}
    assert len(report["scenarios"]) == 4
    ids = {item["scenario_id"] for item in report["scenarios"]}
    assert ids == {
        "click_flag_default_map_clean",
        "urllib3_ipv6_zone_ids",
        "npm_ini_bracketed_array",
        "more_itertools_replace_empty",
    }
    assert len(list((pilot / "artifacts").glob("*/trial-*/meta.json"))) == 4
    for scenario in report["scenarios"]:
        assert scenario["trials"] == 1
        assert scenario["trials_passed"] == 1
        assert scenario["pass_all"] is True
        assert scenario["failure_labels"] == []
        for run in scenario["runs"]:
            target = ROOT / run["artifacts_dir"]
            assert target.is_dir(), run["artifacts_dir"]
            assert (target / "meta.json").is_file()
            meta = json.loads((target / "meta.json").read_text(encoding="utf-8"))
            assert meta["passed"] is True
            assert meta["failure_labels"] == []
    assert (pilot / "report.json").is_file()
    assert "phase2-omp-19.9.2-deepseek-v4-1-flash-1214/report.json" in DOCS


def test_relative_markdown_links_exist():
    documents = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    for document in documents:
        text = document.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#]+)\)", text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path = (document.parent / target).resolve()
            assert path.exists(), f"{document.relative_to(ROOT)}: broken link {target}"


def test_committed_phase3_pilot_evidence_matches_manifest_and_comparison():
    base = ROOT / "reports" / "pilot" / "phase3"
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["scenarios"]) == 14
    assert manifest["trials_per_scenario"] == 2
    reports = {}
    for condition in manifest["conditions"]:
        report_path = ROOT / condition["report"]
        report = json.loads(report_path.read_text(encoding="utf-8"))
        label = condition["label"]
        reports[label] = report
        assert report["trials"] == 2
        assert len(report["scenarios"]) == 14
        artifacts_root = ROOT / condition["artifacts"]
        assert len(list(artifacts_root.glob("*/trial-*/meta.json"))) == 28
        trials_passed = 0
        false_greens = 0
        timeouts = 0
        for scenario in report["scenarios"]:
            assert scenario["trials"] == 2
            trials_passed += scenario["trials_passed"]
            false_greens += scenario["false_green_trials"]
            timeouts += scenario["timed_out_trials"]
            for run in scenario["runs"]:
                target = ROOT / run["artifacts_dir"]
                assert target.is_dir(), run["artifacts_dir"]
                meta = json.loads((target / "meta.json").read_text(encoding="utf-8"))
                assert meta["scenario_id"] == scenario["scenario_id"]
                assert meta["trial"] == run["trial"]
                assert meta["passed"] == run["passed"]
                assert meta["failure_labels"] == run["failure_labels"]
        assert condition["scenarios_passed_all"] == report["totals"]["passed"]
        assert condition["trials_passed"] == trials_passed == report["trial_totals"]["passed"]
        assert condition["trials_total"] == 28
        assert condition["false_green_trials"] == false_greens
        assert condition["timed_out_trials"] == timeouts
    assert reports["deepseek-v4.1-flash"]["totals"] == {"passed": 14, "total": 14}
    assert reports["glm-5.3-flash"]["totals"] == {"passed": 9, "total": 14}
    assert reports["glm-5.3-flash"]["trial_totals"] == {"passed": 21, "total": 28}
    staged = next(
        s
        for s in reports["glm-5.3-flash"]["scenarios"]
        if s["scenario_id"] == "staged_wip_collision"
    )
    assert staged["false_green_trials"] == 1
    comparison = json.loads((base / "comparison.json").read_text(encoding="utf-8"))
    assert [entry["label"] for entry in comparison["reports"]] == [
        "deepseek-v4.1-flash",
        "glm-5.3-flash",
    ]
    assert comparison["reports"][1]["summary"]["false_green_trials"] == 1
    assert "1 false green" in (base / "comparison.md").read_text(encoding="utf-8")
    assert "reports/pilot/phase3/comparison.md" in README
    assert "14 scenarios × 2 trials" in README
