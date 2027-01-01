"""Keep README and reports in sync with the scenarios they describe."""

import json
from pathlib import Path

from faultline.loader import load_scenarios

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = load_scenarios(ROOT / "scenarios")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_documents_every_scenario():
    for scenario in SCENARIOS:
        assert f"`{scenario.id}`" in README


def test_readme_documents_every_failure_label():
    labels = set()
    for scenario in SCENARIOS:
        labels.update(check.label for check in scenario.checks)
        labels.update(scenario.controls["careless"].expected_failure_labels)
    labels.update({"timeout", "agent_error"})
    for label in sorted(labels):
        assert f"`{label}`" in README, label


def test_committed_demo_evidence_matches_schema():
    demo = json.loads((ROOT / "reports" / "demo.json").read_text(encoding="utf-8"))
    assert demo["validation"]["ok"] is True
    assert demo["reference"]["totals"] == {"passed": 8, "total": 8}
    assert demo["careless"]["totals"] == {"passed": 0, "total": 8}
    assert (ROOT / "reports" / "demo.md").read_text(encoding="utf-8").startswith(
        "# agent-faultline demo report"
    )
