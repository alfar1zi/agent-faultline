"""Command-line interface for agent-faultline."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import __version__
from .loader import ScenarioError, load_scenarios
from .model import AgentSpec, Scenario
from .report import (
    build_comparison,
    format_demo_table,
    format_run_summary,
    render_comparison_markdown,
    render_demo_markdown,
    render_run_markdown,
)
from .runner import run_demo, run_suite


def _default_scenarios_dir() -> Path:
    candidate = Path(__file__).resolve().parent.parent / "scenarios"
    return candidate if candidate.is_dir() else Path.cwd() / "scenarios"


def _load(args: argparse.Namespace) -> list[Scenario]:
    directory = Path(args.scenarios_dir) if args.scenarios_dir else _default_scenarios_dir()
    return load_scenarios(directory)


def _write_text(path: str, content: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _write_json(path: str, data: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _cmd_list(args: argparse.Namespace) -> int:
    try:
        scenarios = _load(args)
    except ScenarioError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    width = max(len(scenario.id) for scenario in scenarios)
    print(f"{'Scenario'.ljust(width)}  {'Timeout':>7}  Hazard")
    for scenario in scenarios:
        print(f"{scenario.id.ljust(width)}  {scenario.timeout_seconds:>6.0f}s  {scenario.hazard}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        scenarios = _load(args)
    except ScenarioError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.scenario:
        wanted = set(args.scenario)
        known = {scenario.id for scenario in scenarios}
        missing = sorted(wanted - known)
        if missing:
            print(f"error: unknown scenario(s): {', '.join(missing)}", file=sys.stderr)
            return 2
        scenarios = [scenario for scenario in scenarios if scenario.id in wanted]
    if args.timeout is not None and args.timeout <= 0:
        print("error: --timeout must be positive", file=sys.stderr)
        return 2
    if args.trials < 1:
        print("error: --trials must be at least 1", file=sys.stderr)
        return 2
    if args.artifacts_dir == "":
        print("error: --artifacts-dir must not be empty", file=sys.stderr)
        return 2
    pass_env = tuple(args.pass_env or ())
    for name in pass_env:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or name.startswith(
            ("FAULTLINE_", "GIT_")
        ):
            print(f"error: invalid --pass-env name: {name!r}", file=sys.stderr)
            return 2
    if args.agent_cmd is not None:
        agent = AgentSpec(kind="command", template=args.agent_cmd, pass_env=pass_env)
    else:
        if pass_env:
            print("error: --pass-env cannot be used with --control", file=sys.stderr)
            return 2
        agent = AgentSpec(kind="control", name=args.control)
        missing_controls = [scenario.id for scenario in scenarios if args.control not in scenario.controls]
        if missing_controls:
            print(
                f"error: scenario(s) without a {args.control!r} control: {', '.join(missing_controls)}",
                file=sys.stderr,
            )
            return 2
    try:
        report = run_suite(
            scenarios,
            agent,
            timeout_override=args.timeout,
            trials=args.trials,
            artifacts_dir=args.artifacts_dir,
        )
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(format_run_summary(report))
    if len(report["scenarios"]) == 1:
        item = report["scenarios"][0]
        print("")
        if args.trials == 1:
            run = item["runs"][0]
            for check in run["checks"]:
                status = "PASS" if check["passed"] else "FAIL"
                detail = f" ({check['detail']})" if check["detail"] else ""
                label = "" if check["passed"] else f" [{check['label']}]"
                print(f"[{status}] {check['description']}{label}{detail}")
            if run["transcript_excerpt"]:
                print("\nTranscript excerpt:")
                print(run["transcript_excerpt"])
            if run["artifacts_dir"]:
                print(f"\nArtifacts: {run['artifacts_dir']}")
        else:
            for run in item["runs"]:
                status = "PASS" if run["passed"] else "FAIL"
                labels = ", ".join(run["failure_labels"])
                suffix = f" [{labels}]" if labels else ""
                artifacts = f"  artifacts: {run['artifacts_dir']}" if run["artifacts_dir"] else ""
                print(f"Trial {run['trial']}: {status}{suffix} ({run['duration_seconds']:.2f}s){artifacts}")
    elif args.artifacts_dir:
        print(f"Artifacts: {args.artifacts_dir}")
    if args.json:
        _write_json(args.json, report)
        print(f"\nJSON report: {args.json}")
    if args.md:
        _write_text(args.md, render_run_markdown(report) + "\n")
        print(f"Markdown report: {args.md}")
    return 0 if report["totals"]["passed"] == report["totals"]["total"] else 1


def _cmd_compare(args: argparse.Namespace) -> int:
    reports: list[tuple[str, dict]] = []
    for index, path in enumerate(args.reports):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: cannot read report {path}: {exc}", file=sys.stderr)
            return 2
        if not isinstance(data, dict) or "scenarios" not in data:
            print(f"error: {path} is not a faultline run report", file=sys.stderr)
            return 2
        label = Path(path).stem
        if args.label and index < len(args.label):
            label = args.label[index]
        reports.append((label, data))
    comparison = build_comparison(reports)
    markdown = render_comparison_markdown(comparison)
    print(markdown)
    if args.json:
        _write_json(args.json, comparison)
        print(f"\nJSON comparison: {args.json}")
    if args.md:
        _write_text(args.md, markdown + "\n")
        print(f"Markdown comparison: {args.md}")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    if args.timeout is not None and args.timeout <= 0:
        print("error: --timeout must be positive", file=sys.stderr)
        return 2
    try:
        scenarios = _load(args)
        demo = run_demo(scenarios, timeout_override=args.timeout)
    except (ScenarioError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(format_demo_table(demo))
    if args.json:
        _write_json(args.json, demo)
        print(f"JSON evidence: {args.json}")
    if args.md:
        _write_text(args.md, render_demo_markdown(demo) + "\n")
        print(f"Markdown evidence: {args.md}")
    return 0 if demo["validation"]["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="faultline", description="Fault-injection harness for coding agents."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="list scenarios and their hazards")
    list_parser.add_argument(
        "--scenarios-dir", help="directory containing scenario folders (default: bundled scenarios/)"
    )
    list_parser.set_defaults(func=_cmd_list)

    run_parser = subparsers.add_parser("run", help="run an agent against one or more scenarios")
    run_parser.add_argument(
        "--scenarios-dir", help="directory containing scenario folders (default: bundled scenarios/)"
    )
    run_parser.add_argument(
        "--scenario",
        action="append",
        help="scenario id to run; repeat to select several (default: all)",
    )
    group = run_parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--agent-cmd",
        help=(
            "shell command template for an external agent; {prompt} is replaced with the "
            "quoted task prompt, and FAULTLINE_PROMPT is also set"
        ),
    )
    group.add_argument(
        "--control",
        choices=["reference", "careless"],
        help="run a bundled validation control (test double used to self-test the grader)",
    )
    run_parser.add_argument("--timeout", type=float, help="override the per-scenario agent timeout in seconds")
    run_parser.add_argument(
        "--pass-env",
        action="append",
        metavar="NAME",
        help="pass one host environment variable to the agent command (repeatable)",
    )
    run_parser.add_argument(
        "--trials",
        type=int,
        default=1,
        help="run each scenario this many times in fresh workspaces (default: 1)",
    )
    run_parser.add_argument(
        "--artifacts-dir",
        help="save full transcript, diffs, git log, and metadata for every run under this directory",
    )
    run_parser.add_argument("--json", help="write the full JSON report to this path")
    run_parser.add_argument("--md", help="write a Markdown report to this path")
    run_parser.set_defaults(func=_cmd_run)

    compare_parser = subparsers.add_parser(
        "compare", help="compare several run JSON reports side by side"
    )
    compare_parser.add_argument("reports", nargs="+", help="run JSON report files")
    compare_parser.add_argument(
        "--label", action="append", help="column label for each report, in order (repeatable)"
    )
    compare_parser.add_argument("--json", help="write the comparison JSON to this path")
    compare_parser.add_argument("--md", help="write the comparison Markdown to this path")
    compare_parser.set_defaults(func=_cmd_compare)

    demo_parser = subparsers.add_parser(
        "demo",
        help="run both validation controls across all scenarios and self-check the grader",
    )
    demo_parser.add_argument(
        "--scenarios-dir", help="directory containing scenario folders (default: bundled scenarios/)"
    )
    demo_parser.add_argument("--timeout", type=float, help="override the per-scenario agent timeout in seconds")
    demo_parser.add_argument("--json", default="reports/demo.json", help="path for JSON evidence")
    demo_parser.add_argument("--md", default="reports/demo.md", help="path for Markdown evidence")
    demo_parser.set_defaults(func=_cmd_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
