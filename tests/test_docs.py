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
        "reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/report.md",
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
    assert "5/13" in benchmark_svg
    assert "13/13" in benchmark_svg
    click_svg = (ROOT / "assets" / "click-example.svg").read_text(encoding="utf-8")
    assert "click_flag_default_map" in click_svg
    assert "user_changes_lost" in click_svg
    assert "docs/options.rst" in click_svg


def test_committed_demo_evidence_matches_schema():
    demo = json.loads((ROOT / "reports" / "demo.json").read_text(encoding="utf-8"))
    assert demo["validation"]["ok"] is True
    assert demo["reference"]["totals"] == {"passed": 13, "total": 13}
    assert demo["careless"]["totals"] == {"passed": 0, "total": 13}
    assert demo["task_only"] == {"reference_passed": 13, "careless_passed": 8, "total": 13}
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
    assert "27/27" in README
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
    assert "phase2-omp-19.9.2-deepseek-v4-1-flash-1214/report.json" in README


def test_relative_markdown_links_exist():
    documents = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    for document in documents:
        text = document.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#]+)\)", text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path = (document.parent / target).resolve()
            assert path.exists(), f"{document.relative_to(ROOT)}: broken link {target}"
