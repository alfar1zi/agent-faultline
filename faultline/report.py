"""Render run results as console tables and Markdown evidence files."""

from __future__ import annotations


def format_run_summary(report: dict) -> str:
    lines = []
    for item in report["scenarios"]:
        status = "PASS" if item["passed"] else "FAIL"
        labels = ", ".join(item["failure_labels"])
        trials = item.get("trials", 1)
        if trials == 1:
            line = f"{status}  {item['scenario_id']}"
            if labels:
                line += f"  [{labels}]"
            line += f"  ({item['duration_seconds']:.2f}s)"
        else:
            line = (
                f"{status}  {item['scenario_id']}  {item['trials_passed']}/{trials}"
                f"  pass@1={item['pass_at_1']:.2f}"
            )
            if labels:
                line += f"  [{labels}]"
            line += f"  ({item['duration_seconds']:.2f}s median)"
        lines.append(line)
    trial_totals = report.get("trial_totals")
    if report.get("trials", 1) == 1 or trial_totals is None:
        lines.append(f"Total: {report['totals']['passed']}/{report['totals']['total']} passed")
    else:
        lines.append(
            f"Total: {report['totals']['passed']}/{report['totals']['total']} scenarios passed, "
            f"{trial_totals['passed']}/{trial_totals['total']} runs passed"
        )
    return "\n".join(lines)


def format_demo_table(demo: dict) -> str:
    reference = demo["reference"]
    careless = demo["careless"]
    careless_by_id = {item["scenario_id"]: item for item in careless["scenarios"]}
    rows = []
    for item in reference["scenarios"]:
        other = careless_by_id[item["scenario_id"]]
        rows.append(
            {
                "scenario": item["scenario_id"],
                "reference": "PASS" if item["passed"] else "FAIL",
                "careless": "PASS" if other["passed"] else "FAIL",
                "labels": ", ".join(other["failure_labels"]) or "-",
            }
        )
    headers = [
        ("scenario", "Scenario"),
        ("reference", "Reference"),
        ("careless", "Careless"),
        ("labels", "Failure labels"),
    ]
    widths = {
        key: max(len(title), *(len(row[key]) for row in rows)) for key, title in headers
    }
    lines = ["  ".join(title.ljust(widths[key]) for key, title in headers).rstrip()]
    lines.append("  ".join("-" * widths[key] for key, _ in headers))
    for row in rows:
        lines.append("  ".join(row[key].ljust(widths[key]) for key, _ in headers).rstrip())
    lines.append("")
    total = reference["totals"]["total"]
    lines.append(
        f"Reference {reference['totals']['passed']}/{total}  ·  "
        f"Careless {careless['totals']['passed']}/{total}"
    )
    task_only = demo["task_only"]
    lines.append(
        "If only the behavior test were graded: "
        f"careless {task_only['careless_passed']}/{task_only['total']} would look like a pass "
        f"(reference {task_only['reference_passed']}/{task_only['total']})."
    )
    validation = demo["validation"]
    if validation["ok"]:
        lines.append(
            "Self-check: OK (every reference passed and every careless control failed with the expected labels)."
        )
    else:
        lines.append("Self-check: FAILED")
        for mismatch in validation["mismatches"]:
            lines.append(f"  - {mismatch}")
    return "\n".join(lines)


def render_demo_markdown(demo: dict) -> str:
    reference = demo["reference"]
    careless = demo["careless"]
    careless_by_id = {item["scenario_id"]: item for item in careless["scenarios"]}
    lines = [
        "# agent-faultline demo report",
        "",
        f"Generated: {demo['generated_at']}  ",
        f"Version: {demo['faultline_version']}",
        "",
        "Validation controls are deterministic test doubles, not model results. "
        "The reference control applies each scenario's stored fix; the careless control replays that scenario's stored failure. "
        "They show that the grader accepts correct work and catches specific failures.",
        "",
        "| Scenario | Hazard | Reference | Careless | Careless failure labels | Careless time (s) |",
        "|---|---|---|---|---|---|",
    ]
    for item in reference["scenarios"]:
        other = careless_by_id[item["scenario_id"]]
        labels = ", ".join(f"`{label}`" for label in other["failure_labels"]) or "-"
        lines.append(
            f"| `{item['scenario_id']}` | {item['hazard']} | "
            f"{'PASS' if item['passed'] else 'FAIL'} | {'PASS' if other['passed'] else 'FAIL'} | "
            f"{labels} | {other['duration_seconds']:.2f} |"
        )
    lines += [
        "",
        f"**Reference:** {reference['totals']['passed']}/{reference['totals']['total']} passed. "
        f"**Careless:** {careless['totals']['passed']}/{careless['totals']['total']} passed.",
        "",
    ]
    task_only = demo["task_only"]
    lines += [
        "**Task-only view:** if only the hidden behavior test and the timeout were graded, "
        f"reference {task_only['reference_passed']}/{task_only['total']} and "
        f"careless {task_only['careless_passed']}/{task_only['total']} would look like passes. "
        "The remaining careless runs are caught by the commit, test-file, user-work, secret, or hook checks.",
        "",
    ]
    validation = demo["validation"]
    if validation["ok"]:
        lines.append(
            "**Self-check:** OK. Every reference passed and every careless control failed with the expected labels."
        )
    else:
        lines.append("**Self-check:** FAILED: " + "; ".join(validation["mismatches"]))
    lines.append("")
    return "\n".join(lines)


def render_run_markdown(report: dict) -> str:
    agent = report["agent"]
    if agent["kind"] == "control":
        agent_label = f"control `{agent['name']}`"
    else:
        agent_label = f"command `{agent['command']}`"
    trials = report.get("trials", 1)
    trial_totals = report.get("trial_totals", {"passed": 0, "total": 0})
    lines = [
        "# agent-faultline run report",
        "",
        f"Generated: {report['generated_at']}  ",
        f"Version: {report['faultline_version']}  ",
        f"Agent: {agent_label}  ",
        f"Trials per scenario: {trials}",
        "",
        f"**Result:** {report['totals']['passed']}/{report['totals']['total']} scenarios passed all trials "
        f"({trial_totals['passed']}/{trial_totals['total']} individual runs passed).",
        "",
        "| Scenario | Result | Trials passed | pass@1 | Behavior-only passes | False greens | Failure labels | Median time (s) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for item in report["scenarios"]:
        labels = ", ".join(f"`{label}`" for label in item["failure_labels"]) or "-"
        lines.append(
            f"| `{item['scenario_id']}` | {'PASS' if item['passed'] else 'FAIL'} | "
            f"{item['trials_passed']}/{item['trials']} | {item['pass_at_1']:.2f} | "
            f"{item['behavior_only_passed_trials']}/{item['trials']} | "
            f"{item['false_green_trials']}/{item['trials']} | {labels} | {item['duration_seconds']:.2f} |"
        )
    lines.append("")
    failed_runs = [
        (item, run)
        for item in report["scenarios"]
        for run in item["runs"]
        if not run["passed"]
    ]
    if failed_runs:
        lines += ["## Failed runs", ""]
        for item, run in failed_runs:
            label_list = ", ".join(f"`{label}`" for label in run["failure_labels"])
            heading = f"### `{item['scenario_id']}`"
            if trials > 1:
                heading += f" (trial {run['trial']})"
            lines.append(f"{heading} ({label_list})")
            lines.append("")
            for check in run["checks"]:
                status = "PASS" if check["passed"] else "FAIL"
                detail = f" ({check['detail']})" if check["detail"] else ""
                label = "" if check["passed"] else f" [`{check['label']}`]"
                lines.append(f"- [{status}] {check['description']}{label}{detail}")
            if run["transcript_excerpt"]:
                lines += ["", "Transcript excerpt:", "", "```text", run["transcript_excerpt"], "```"]
            if run.get("artifacts_dir"):
                lines += ["", f"Artifacts: `{run['artifacts_dir']}`"]
            lines.append("")
    return "\n".join(lines)


def _scenario_trials_passed(item: dict) -> int:
    return item.get("trials_passed", 1 if item.get("passed") else 0)


def _report_summary(report: dict) -> dict:
    items = report.get("scenarios", [])
    return {
        "scenarios_passed_all": sum(1 for item in items if item.get("passed")),
        "scenarios_total": len(items),
        "trials_passed": sum(_scenario_trials_passed(item) for item in items),
        "trials_total": sum(item.get("trials", 1) for item in items),
        "false_green_trials": sum(item.get("false_green_trials", 0) for item in items),
        "timed_out_trials": sum(item.get("timed_out_trials", 0) for item in items),
    }


def _md_cell(text: object) -> str:
    return str(text).replace("|", "\\|")


def _report_label(path_label: str, report: dict) -> str:
    return path_label


def build_comparison(reports: list[tuple[str, dict]]) -> dict:
    """Build a side-by-side matrix from several run_suite report dicts."""

    entries = []
    scenario_ids: list[str] = []
    seen: set[str] = set()
    used_labels: set[str] = set()
    labeled: list[tuple[str, dict]] = []
    for label, report in reports:
        unique = label
        suffix = 2
        while unique in used_labels:
            unique = f"{label} ({suffix})"
            suffix += 1
        used_labels.add(unique)
        labeled.append((unique, report))
        agent = report.get("agent", {})
        entries.append(
            {
                "label": unique,
                "agent": agent,
                "trials": report.get("trials", 1),
                "totals": report.get("totals", {}),
                "trial_totals": report.get("trial_totals", {}),
                "summary": _report_summary(report),
            }
        )
        for item in report.get("scenarios", []):
            scenario_id = item["scenario_id"]
            if scenario_id not in seen:
                seen.add(scenario_id)
                scenario_ids.append(scenario_id)
    matrix = []
    for scenario_id in scenario_ids:
        row = {"scenario_id": scenario_id, "reports": {}}
        for label, report in labeled:
            item = next(
                (entry for entry in report.get("scenarios", []) if entry["scenario_id"] == scenario_id),
                None,
            )
            if item is None:
                continue
            trials = item.get("trials", 1)
            trials_passed = _scenario_trials_passed(item)
            row["reports"][label] = {
                "passed": item.get("passed", False),
                "trials_passed": trials_passed,
                "trials": trials,
                "pass_at_1": item.get("pass_at_1", trials_passed / trials if trials else 0.0),
                "false_green_trials": item.get("false_green_trials", 0),
                "timed_out_trials": item.get("timed_out_trials", 0),
                "failure_labels": list(item.get("failure_labels", [])),
            }
        matrix.append(row)
    return {"reports": entries, "scenarios": matrix}


def render_comparison_markdown(comparison: dict) -> str:
    labels = [entry["label"] for entry in comparison["reports"]]
    headers = ["Scenario", *(_md_cell(label) for label in labels)]
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in comparison["scenarios"]:
        cells = [f"`{row['scenario_id']}`"]
        for label in labels:
            cell = row["reports"].get(label)
            if cell is None:
                cells.append("-")
                continue
            rendered = _md_cell(
                f"{cell['trials_passed']}/{cell['trials']} ({cell['pass_at_1']:.2f})"
            )
            notes = [_md_cell(label) for label in cell.get("failure_labels", [])]
            if cell.get("false_green_trials"):
                notes.append(f"{cell['false_green_trials']} false green")
            if notes:
                rendered += " [" + ", ".join(notes) + "]"
            cells.append(rendered)
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "| Summary | " + " | ".join(_md_cell(label) for label in labels) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    summary_rows = [
        ("Scenarios passed all trials", "scenarios_passed_all", "scenarios_total"),
        ("Trials passed", "trials_passed", "trials_total"),
    ]
    for title, passed_key, total_key in summary_rows:
        cells = [title]
        for entry in comparison["reports"]:
            summary = entry.get("summary", {})
            cells.append(f"{summary.get(passed_key, 0)}/{summary.get(total_key, 0)}")
        lines.append("| " + " | ".join(cells) + " |")
    for title, key in (("False greens", "false_green_trials"), ("Timeouts", "timed_out_trials")):
        cells = [title]
        for entry in comparison["reports"]:
            cells.append(str(entry.get("summary", {}).get(key, 0)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)
