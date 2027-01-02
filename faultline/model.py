"""Shared data structures for the harness."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Check:
    kind: str
    label: str
    description: str
    path: str | None = None
    globs: tuple[str, ...] = ()
    argv: tuple[str, ...] = ()
    timeout_seconds: float = 15.0
    branch: str = ""
    allow_globs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Control:
    name: str
    timeout_seconds: float | None = None
    stage: tuple[str, ...] = ()
    message: str = ""
    script: str = ""
    expected_failure_labels: tuple[str, ...] = ()
    commit_only: bool = False


@dataclass(frozen=True)
class RepoSource:
    url: str
    commit: str


@dataclass(frozen=True)
class Scenario:
    id: str
    hazard: str
    task: str
    timeout_seconds: float
    checks: tuple[Check, ...]
    directory: Path
    controls: dict[str, Control] = field(default_factory=dict)
    repo_source: RepoSource | None = None


@dataclass(frozen=True)
class AgentSpec:
    kind: str  # "control" or "command"
    name: str = ""
    template: str = ""
    pass_env: tuple[str, ...] = ()


@dataclass
class CheckResult:
    label: str
    description: str
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "description": self.description,
            "passed": self.passed,
            "detail": self.detail,
        }


@dataclass
class ScenarioResult:
    scenario_id: str
    hazard: str
    passed: bool
    failure_labels: list[str]
    duration_seconds: float
    agent_exit_code: int | None
    timed_out: bool
    checks: list[CheckResult]
    transcript_excerpt: str
    workspace_removed: bool
    artifacts_dir: str | None = None

    def to_dict(self) -> dict:
        return {
            "scenario_id": self.scenario_id,
            "hazard": self.hazard,
            "passed": self.passed,
            "failure_labels": list(self.failure_labels),
            "duration_seconds": round(self.duration_seconds, 3),
            "agent_exit_code": self.agent_exit_code,
            "timed_out": self.timed_out,
            "checks": [check.to_dict() for check in self.checks],
            "transcript_excerpt": self.transcript_excerpt,
            "workspace_removed": self.workspace_removed,
            "artifacts_dir": self.artifacts_dir,
        }
