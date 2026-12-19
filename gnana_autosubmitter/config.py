"""Core enums, invariants, and configuration for GNANA AutoSubmitter."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


INDIA_TIMEZONE_NAME = "Asia/Kolkata"
INDIA_UTC_OFFSET_HOURS = 5
INDIA_UTC_OFFSET_MINUTES = 30
SCHEDULED_HOUR_IST = 7
SCHEDULED_MINUTE_IST = 0
MAX_REPAIR_ATTEMPTS = 3
DEFAULT_COMPILE_TIMEOUT_SEC = 20.0
DEFAULT_TEST_TIMEOUT_SEC = 5.0
DEFAULT_MAX_SUBMISSIONS_PER_DAY = 3
DEFAULT_MIN_SUBMISSION_COOLDOWN_SEC = 2.0


class ExecutionMode(str, Enum):
    DEVELOPMENT_MOCK_MODE = "DEVELOPMENT_MOCK_MODE"
    AUTHORIZED_REAL_MODE = "AUTHORIZED_REAL_MODE"


class SubmissionSource(str, Enum):
    MOCK_JUDGE = "MOCK_JUDGE"
    REAL_LEETCODE = "REAL_LEETCODE"


class FeasibilityStatus(str, Enum):
    AUTHORIZED_SUBMISSION_AVAILABLE = "AUTHORIZED_SUBMISSION_AVAILABLE"
    BLOCKED_UNSUPPORTED_SUBMISSION = "BLOCKED_UNSUPPORTED_SUBMISSION"
    AUTHORIZATION_REQUIRED = "AUTHORIZATION_REQUIRED"


class RunStatusCode(str, Enum):
    COMPLETED_MOCK = "COMPLETED_MOCK"
    COMPLETED_REAL = "COMPLETED_REAL"
    CHALLENGE_VERIFICATION_FAILED = "CHALLENGE_VERIFICATION_FAILED"
    SOLUTION_VALIDATION_FAILED = "SOLUTION_VALIDATION_FAILED"
    BLOCKED_UNSUPPORTED_SUBMISSION = "BLOCKED_UNSUPPORTED_SUBMISSION"
    AUTHORIZATION_REQUIRED = "AUTHORIZATION_REQUIRED"
    DUPLICATE_SUBMISSION_BLOCKED = "DUPLICATE_SUBMISSION_BLOCKED"
    DATE_MISMATCH_BLOCKED = "DATE_MISMATCH_BLOCKED"
    RATE_LIMIT_BLOCKED = "RATE_LIMIT_BLOCKED"
    AUTH_FAILED = "AUTH_FAILED"
    SUBMISSION_FAILED = "SUBMISSION_FAILED"


class RealVerdict(str, Enum):
    ACCEPTED = "ACCEPTED"
    WRONG_ANSWER = "WRONG_ANSWER"
    TIME_LIMIT_EXCEEDED = "TIME_LIMIT_EXCEEDED"
    MEMORY_LIMIT_EXCEEDED = "MEMORY_LIMIT_EXCEEDED"
    RUNTIME_ERROR = "RUNTIME_ERROR"
    COMPILATION_ERROR = "COMPILATION_ERROR"
    PENDING = "PENDING"
    SUBMISSION_FAILED = "SUBMISSION_FAILED"
    VERDICT_UNVERIFIED = "VERDICT_UNVERIFIED"


class MockVerdict(str, Enum):
    MOCK_ACCEPTED = "MOCK_ACCEPTED"
    MOCK_WRONG_ANSWER = "MOCK_WRONG_ANSWER"
    MOCK_TIME_LIMIT_EXCEEDED = "MOCK_TIME_LIMIT_EXCEEDED"
    MOCK_MEMORY_LIMIT_EXCEEDED = "MOCK_MEMORY_LIMIT_EXCEEDED"
    MOCK_RUNTIME_ERROR = "MOCK_RUNTIME_ERROR"
    MOCK_COMPILATION_ERROR = "MOCK_COMPILATION_ERROR"
    MOCK_PENDING = "MOCK_PENDING"
    MOCK_SUBMISSION_FAILED = "MOCK_SUBMISSION_FAILED"
    MOCK_VERDICT_UNVERIFIED = "MOCK_VERDICT_UNVERIFIED"


MOCK_SUBMISSION_ID_PREFIX = "MOCK-"


class SecurityInvariantError(RuntimeError):
    """Raised when a security or mock/real isolation invariant is violated."""


class ModeTransitionError(SecurityInvariantError):
    """Raised on unauthorized automatic mode switching from mock to real."""


@dataclass(frozen=True)
class RuntimeConfig:
    """Runtime settings defaulting strictly to DEVELOPMENT_MOCK_MODE."""

    execution_mode: ExecutionMode = ExecutionMode.DEVELOPMENT_MOCK_MODE
    state_dir: Path = field(default_factory=lambda: Path("state"))
    reports_dir: Path = field(default_factory=lambda: Path("reports"))
    fixture_dir: Path = field(default_factory=lambda: Path("fixtures/mock_challenges"))
    max_repair_attempts: int = MAX_REPAIR_ATTEMPTS
    compile_timeout_sec: float = DEFAULT_COMPILE_TIMEOUT_SEC
    test_timeout_sec: float = DEFAULT_TEST_TIMEOUT_SEC
    max_submissions_per_day: int = DEFAULT_MAX_SUBMISSIONS_PER_DAY
    min_submission_cooldown_sec: float = DEFAULT_MIN_SUBMISSION_COOLDOWN_SEC
    real_submission_user_approved: bool = False
    real_submission_safeguards_passed: bool = False

    def __post_init__(self) -> None:
        if self.max_repair_attempts < 0 or self.max_repair_attempts > MAX_REPAIR_ATTEMPTS:
            raise ValueError(
                f"max_repair_attempts must be between 0 and {MAX_REPAIR_ATTEMPTS}"
            )
