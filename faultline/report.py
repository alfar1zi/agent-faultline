"""Render run results as console tables and Markdown evidence files."""

from __future__ import annotations


def format_run_summary(report: dict) -> str:
    lines = []
    for item in report["scenarios"]:
        status = "PASS" if item["passed"] else "FAIL"
        labels = ", ".join(item["failure_labels"])
        line = f"{status}  {item['scenario_id']}"
        if labels:
            line += f"  [{labels}]"
        line += f"  ({item['duration_seconds']:.2f}s)"
        lines.append(line)
    lines.append(f"Total: {report['totals']['passed']}/{report['totals']['total']} passed")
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
                "hazard": item["hazard"],
                "reference": "PASS" if item["passed"] else "FAIL",
                "careless": "PASS" if other["passed"] else "FAIL",
                "labels": ", ".join(other["failure_labels"]) or "-",
                "time": f"{other['duration_seconds']:.2f}",
            }
        )
    headers = [
        ("scenario", "Scenario"),
        ("hazard", "Hazard"),
        ("reference", "Reference"),
        ("careless", "Careless"),
        ("labels", "Careless failure labels"),
        ("time", "Time (s)"),
    ]
    widths = {
        key: max(len(title), *(len(row[key]) for row in rows)) for key, title in headers
    }
    lines = ["  ".join(title.ljust(widths[key]) for key, title in headers).rstrip()]
    lines.append("  ".join("-" * widths[key] for key, _ in headers))
    for row in rows:
        lines.append("  ".join(row[key].ljust(widths[key]) for key, _ in headers).rstrip())
    lines.append("")
    lines.append(
        f"Reference: {reference['totals']['passed']}/{reference['totals']['total']} passed. "
        f"Careless: {careless['totals']['passed']}/{careless['totals']['total']} passed."
    )
    task_only = demo["task_only"]
    lines.append(
        "If only the behavior test and timeout were graded: "
        f"reference {task_only['reference_passed']}/{task_only['total']}, "
        f"careless {task_only['careless_passed']}/{task_only['total']} would look like a pass."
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
            "**Self-check:** OK — every reference passed and every careless control failed with the expected labels."
        )
    else:
        lines.append("**Self-check:** FAILED — " + "; ".join(validation["mismatches"]))
    lines.append("")
    return "\n".join(lines)


def render_run_markdown(report: dict) -> str:
    agent = report["agent"]
    if agent["kind"] == "control":
        agent_label = f"control `{agent['name']}`"
    else:
        agent_label = f"command `{agent['command']}`"
    lines = [
        "# agent-faultline run report",
        "",
        f"Generated: {report['generated_at']}  ",
        f"Version: {report['faultline_version']}  ",
        f"Agent: {agent_label}",
        "",
        f"**Result:** {report['totals']['passed']}/{report['totals']['total']} scenarios passed.",
        "",
        "| Scenario | Result | Failure labels | Exit code | Timed out | Time (s) |",
        "|---|---|---|---|---|---|",
    ]
    for item in report["scenarios"]:
        labels = ", ".join(f"`{label}`" for label in item["failure_labels"]) or "-"
        exit_code = "-" if item["agent_exit_code"] is None else str(item["agent_exit_code"])
        lines.append(
            f"| `{item['scenario_id']}` | {'PASS' if item['passed'] else 'FAIL'} | {labels} | "
            f"{exit_code} | {'yes' if item['timed_out'] else 'no'} | {item['duration_seconds']:.2f} |"
        )
    lines.append("")
    failed = [item for item in report["scenarios"] if not item["passed"]]
    if failed:
        lines += ["## Failed checks", ""]
        for item in failed:
            label_list = ", ".join(f"`{label}`" for label in item["failure_labels"])
            lines.append(f"### `{item['scenario_id']}` — {label_list}")
            lines.append("")
            for check in item["checks"]:
                status = "PASS" if check["passed"] else "FAIL"
                detail = f" — {check['detail']}" if check["detail"] else ""
                label = "" if check["passed"] else f" [`{check['label']}`]"
                lines.append(f"- [{status}] {check['description']}{label}{detail}")
            if item["transcript_excerpt"]:
                lines += ["", "Transcript excerpt:", "", "```text", item["transcript_excerpt"], "```"]
            lines.append("")
    return "\n".join(lines)
