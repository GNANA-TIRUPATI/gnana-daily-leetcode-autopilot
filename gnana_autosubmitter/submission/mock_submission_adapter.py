"""MockSubmissionAdapter wrapping MockAuthService, MockJudgeServer, and safeguards."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from gnana_autosubmitter.config import ExecutionMode, SubmissionSource
from gnana_autosubmitter.models import SubmissionReceipt, SubmissionRequest
from gnana_autosubmitter.monitoring.failure_handler import FailureHandler, TransientNetworkError
from gnana_autosubmitter.monitoring.security import RateLimiter
from gnana_autosubmitter.storage.submission_history import SubmissionHistoryStore
from gnana_autosubmitter.submission.mock_auth import (
    MockAuthenticationError,
    MockAuthService,
    MockCredentials,
    MockSession,
    MockSessionExpiredError,
)
from gnana_autosubmitter.submission.mock_judge import MockJudgeServer
from gnana_autosubmitter.submission.submission_interface import (
    RawVerdictPayload,
    SubmissionAdapter,
)


class MockSubmissionAdapter(SubmissionAdapter):
    """Simulated submission adapter strictly confined to DEVELOPMENT_MOCK_MODE."""

    def __init__(
        self,
        auth_service: MockAuthService,
        judge_server: MockJudgeServer,
        submission_history: SubmissionHistoryStore,
        rate_limiter: RateLimiter | None = None,
        failure_handler: FailureHandler | None = None,
        credentials: MockCredentials | None = None,
        current_date_ist_provider: Callable[[], str] | None = None,
    ) -> None:
        self.auth_service = auth_service
        self.judge_server = judge_server
        self.submission_history = submission_history
        self.rate_limiter = rate_limiter or RateLimiter()
        self.failure_handler = failure_handler or FailureHandler()
        self._credentials = credentials or auth_service.default_dummy_credentials
        self._current_date_ist_provider: Callable[[], str] = current_date_ist_provider or (lambda: "")
        self._session: MockSession | None = None

    @property
    def source(self) -> SubmissionSource:
        return SubmissionSource.MOCK_JUDGE

    def ensure_authenticated(self) -> MockSession:
        try:
            self.auth_service.validate_session(self._session)
        except MockSessionExpiredError:
            self._session = self.auth_service.authenticate(self._credentials)
        assert self._session is not None
        return self._session

    def submit(self, request: SubmissionRequest) -> SubmissionReceipt:
        now_utc = datetime.now(timezone.utc).isoformat()
        if request.execution_mode != ExecutionMode.DEVELOPMENT_MOCK_MODE:
            return SubmissionReceipt(
                submission_id="",
                submission_source=self.source,
                status="SUBMISSION_BLOCKED",
                submitted_at_utc=now_utc,
                problem_number=request.problem_number,
                problem_slug=request.problem_slug,
                execution_date=request.execution_date,
                error_code="MODE_ISOLATION_VIOLATION",
                error_message="MockSubmissionAdapter cannot run outside DEVELOPMENT_MOCK_MODE.",
            )

        expected_date = self._current_date_ist_provider()
        if expected_date and request.execution_date != expected_date:
            return SubmissionReceipt(
                submission_id="",
                submission_source=self.source,
                status="DATE_MISMATCH_BLOCKED",
                submitted_at_utc=now_utc,
                problem_number=request.problem_number,
                problem_slug=request.problem_slug,
                execution_date=request.execution_date,
                error_code="DATE_MISMATCH_BLOCKED",
                error_message=(
                    f"Refused mock submission for {request.execution_date}; "
                    f"today (Asia/Kolkata) is {expected_date}."
                ),
            )

        if self.submission_history.has_submission(
            source=SubmissionSource.MOCK_JUDGE,
            execution_date=request.execution_date,
            problem_number=request.problem_number,
        ):
            return SubmissionReceipt(
                submission_id="",
                submission_source=self.source,
                status="DUPLICATE_SUBMISSION_BLOCKED",
                submitted_at_utc=now_utc,
                problem_number=request.problem_number,
                problem_slug=request.problem_slug,
                execution_date=request.execution_date,
                error_code="DUPLICATE_SUBMISSION_BLOCKED",
                error_message=(
                    f"Duplicate mock submission prevented for {request.execution_date} "
                    f"problem #{request.problem_number}."
                ),
            )

        allowed, reason = self.rate_limiter.check_and_record(request.execution_date)
        if not allowed:
            return SubmissionReceipt(
                submission_id="",
                submission_source=self.source,
                status="RATE_LIMIT_BLOCKED",
                submitted_at_utc=now_utc,
                problem_number=request.problem_number,
                problem_slug=request.problem_slug,
                execution_date=request.execution_date,
                error_code="RATE_LIMIT_BLOCKED",
                error_message=reason,
            )

        try:
            self.ensure_authenticated()
        except MockAuthenticationError as exc:
            return SubmissionReceipt(
                submission_id="",
                submission_source=self.source,
                status="AUTH_FAILED",
                submitted_at_utc=now_utc,
                problem_number=request.problem_number,
                problem_slug=request.problem_slug,
                execution_date=request.execution_date,
                error_code="AUTH_FAILED",
                error_message=self.failure_handler.sanitize_error(exc),
            )

        try:
            submission_id = self.failure_handler.run_with_retry(
                lambda: self.judge_server.accept_submission(request),
                operation_name="mock_judge_submit",
                retryable_types=(TransientNetworkError,),
            )
        except TransientNetworkError as exc:
            return SubmissionReceipt(
                submission_id="",
                submission_source=self.source,
                status="MOCK_SUBMISSION_FAILED",
                submitted_at_utc=now_utc,
                problem_number=request.problem_number,
                problem_slug=request.problem_slug,
                execution_date=request.execution_date,
                error_code="NETWORK_FAILURE",
                error_message=self.failure_handler.sanitize_error(exc),
            )

        return SubmissionReceipt(
            submission_id=submission_id,
            submission_source=self.source,
            status="SUBMITTED",
            submitted_at_utc=now_utc,
            problem_number=request.problem_number,
            problem_slug=request.problem_slug,
            execution_date=request.execution_date,
        )

    def get_verdict(self, submission_id: str) -> RawVerdictPayload:
        return self.judge_server.fetch_verdict(submission_id)
