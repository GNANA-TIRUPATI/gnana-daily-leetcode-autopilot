"""Structured domain models for GNANA AutoSubmitter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from gnana_autosubmitter.config import (
    ExecutionMode,
    FeasibilityStatus,
    SubmissionSource,
)


@dataclass(frozen=True)
class ExampleCase:
    """Official or mock example test case."""

    name: str
    args: dict[str, Any]
    expected: Any
    explanation: str = ""
    origin: str = "example"


@dataclass(frozen=True)
class ParameterSpec:
    """Typed parameter definition for Java method generation and test harness."""

    name: str
    java_type: str
    min_value: int | None = None
    max_value: int | None = None
    min_length: int | None = None
    max_length: int | None = None


@dataclass(frozen=True)
class ProblemSignature:
    """Exact LeetCode-compatible Java method signature."""

    class_name: str
    method_name: str
    return_java_type: str
    parameters: tuple[ParameterSpec, ...]


@dataclass(frozen=True)
class ChallengeRecord:
    """Date-scoped daily challenge metadata."""

    challenge_date: str  # YYYY-MM-DD in Asia/Kolkata
    title: str
    problem_number: int
    slug: str
    url: str
    difficulty: str
    source: str  # e.g. "mock_fixture" or "official"
    source_verified: bool
    problem_statement: str
    input_format: str
    output_format: str
    constraints: tuple[str, ...]
    examples: tuple[ExampleCase, ...]
    signature: ProblemSignature
    problem_type: str
    is_mock_fixture: bool = False
    hints: tuple[str, ...] = ()
    edge_case_notes: tuple[str, ...] = ()
    hidden_tests: tuple[ExampleCase, ...] = ()


@dataclass(frozen=True)
class ChallengeVerificationResult:
    verified: bool
    status_code: str
    reason: str
    expected_date_ist: str
    challenge: ChallengeRecord | None = None


@dataclass(frozen=True)
class FeasibilityReport:
    status: FeasibilityStatus
    official_api_available: bool
    oauth_available: bool
    tos_permits_unattended_submission: bool
    robots_permits_submit_endpoint: bool
    reasons: tuple[str, ...]
    checked_at_utc: str


@dataclass(frozen=True)
class ProblemAnalysis:
    problem_number: int
    title: str
    slug: str
    statement: str
    input_format: str
    output_format: str
    constraints: tuple[str, ...]
    official_examples: tuple[ExampleCase, ...]
    edge_cases: tuple[str, ...]
    missing_fields: tuple[str, ...]
    requires_long_arithmetic: bool


@dataclass(frozen=True)
class AlgorithmPlan:
    selected_algorithm: str
    category: str
    considered_approaches: tuple[str, ...]
    rejected_approaches: tuple[str, ...]
    rationale: str
    time_complexity: str
    space_complexity: str
    overflow_considerations: str


@dataclass(frozen=True)
class JavaSolution:
    class_name: str
    method_name: str
    java_source: str
    java_version: str
    time_complexity: str
    space_complexity: str
    algorithm_name: str
    attempt: int
    overflow_safe: bool
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class CompilationResult:
    success: bool
    javac_version: str
    command: tuple[str, ...]
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False


@dataclass(frozen=True)
class TestCaseResult:
    name: str
    passed: bool
    origin: str
    expected: str
    actual: str
    error: str = ""
    duration_ms: int = 0


@dataclass(frozen=True)
class ValidationResult:
    passed: bool
    status_code: str
    compilation: CompilationResult
    test_results: tuple[TestCaseResult, ...]
    attempts_used: int
    final_solution: JavaSolution
    diagnostics: tuple[str, ...] = ()


@dataclass(frozen=True)
class SubmissionRequest:
    execution_date: str
    problem_number: int
    problem_slug: str
    problem_url: str
    language: str
    java_source: str
    execution_mode: ExecutionMode
    problem_type: str = ""
    run_id: str = ""


@dataclass(frozen=True)
class SubmissionReceipt:
    submission_id: str
    submission_source: SubmissionSource
    status: str
    submitted_at_utc: str
    problem_number: int
    problem_slug: str
    execution_date: str
    error_code: str = ""
    error_message: str = ""


@dataclass(frozen=True)
class VerdictResult:
    submission_id: str
    submission_source: SubmissionSource
    verdict: str
    verified: bool
    is_mock: bool
    raw_status: str
    runtime_ms: int | None = None
    memory_kb: int | None = None
    detail: str = ""
    poll_attempts: int = 1


@dataclass(frozen=True)
class ExecutionReport:
    run_id: str
    date: str
    timezone: str
    started_at_utc: str
    started_at_ist: str
    completed_at_utc: str
    completed_at_ist: str
    execution_mode: str
    feasibility_status: str
    challenge_verified: bool
    source: str
    status_code: str
    problem_title: str = ""
    problem_number: int | None = None
    problem_slug: str = ""
    problem_url: str = ""
    language: str = "Java"
    java_version: str = ""
    algorithm: str = ""
    time_complexity: str = ""
    space_complexity: str = ""
    compilation: str = "NOT_RUN"
    test_results: str = "NOT_RUN"
    repair_attempts: int = 0
    submission_source: str = ""
    submission_id: str = ""
    verdict: str = ""
    error_detail: str = ""
    steps_completed: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "date": self.date,
            "timezone": self.timezone,
            "started_at_utc": self.started_at_utc,
            "started_at_ist": self.started_at_ist,
            "completed_at_utc": self.completed_at_utc,
            "completed_at_ist": self.completed_at_ist,
            "execution_mode": self.execution_mode,
            "feasibility_status": self.feasibility_status,
            "challenge_verified": self.challenge_verified,
            "source": self.source,
            "status_code": self.status_code,
            "problem_title": self.problem_title,
            "problem_number": self.problem_number,
            "problem_slug": self.problem_slug,
            "problem_url": self.problem_url,
            "language": self.language,
            "java_version": self.java_version,
            "algorithm": self.algorithm,
            "time_complexity": self.time_complexity,
            "space_complexity": self.space_complexity,
            "compilation": self.compilation,
            "test_results": self.test_results,
            "repair_attempts": self.repair_attempts,
            "submission_source": self.submission_source,
            "submission_id": self.submission_id,
            "verdict": self.verdict,
            "error_detail": self.error_detail,
            "steps_completed": list(self.steps_completed),
        }
