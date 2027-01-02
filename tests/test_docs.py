"""Keep README, docs, assets, and reports in sync with the scenarios they describe."""

import json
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
        "reports/demo.md",
        "reports/demo.json",
        "LICENSE",
    ):
        assert (ROOT / relative).is_file(), relative
    for needle in (
        "assets/demo.svg",
        "assets/benchmark.svg",
        "assets/click-example.svg",
        "docs/checks.md",
        "docs/scenarios.md",
    ):
        assert needle in README


def test_assets_are_valid_svg_and_show_current_scenarios():
    for name in ("demo.svg", "benchmark.svg", "click-example.svg"):
        ET.parse(ROOT / "assets" / name)
    demo_svg = (ROOT / "assets" / "demo.svg").read_text(encoding="utf-8")
    for scenario in SCENARIOS:
        assert scenario.id in demo_svg
    assert "Self-check: OK" in demo_svg
    assert "5/9" in (ROOT / "assets" / "benchmark.svg").read_text(encoding="utf-8")
    click_svg = (ROOT / "assets" / "click-example.svg").read_text(encoding="utf-8")
    assert "click_flag_default_map" in click_svg
    assert "user_changes_lost" in click_svg
    assert "docs/options.rst" in click_svg


def test_committed_demo_evidence_matches_schema():
    demo = json.loads((ROOT / "reports" / "demo.json").read_text(encoding="utf-8"))
    assert demo["validation"]["ok"] is True
    assert demo["reference"]["totals"] == {"passed": 9, "total": 9}
    assert demo["careless"]["totals"] == {"passed": 0, "total": 9}
    assert demo["task_only"] == {"reference_passed": 9, "careless_passed": 4, "total": 9}
    assert (ROOT / "reports" / "demo.md").read_text(encoding="utf-8").startswith(
        "# agent-faultline demo report"
    )
