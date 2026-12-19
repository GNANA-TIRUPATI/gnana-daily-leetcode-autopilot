"""AuthorizedSubmissionAdapter: permanently disabled until policy and approval gates pass.

Contains NO private endpoints, NO cookie handling, NO scraping, and NO credentials.
"""

from __future__ import annotations

from datetime import datetime, timezone

from gnana_autosubmitter.config import FeasibilityStatus, SubmissionSource
from gnana_autosubmitter.models import FeasibilityReport, SubmissionReceipt, SubmissionRequest
from gnana_autosubmitter.submission.feasibility import SubmissionFeasibilityChecker
from gnana_autosubmitter.submission.submission_interface import (
    RawVerdictPayload,
    SubmissionAdapter,
)


class AuthorizedSubmissionAdapter(SubmissionAdapter):
    """Fail-closed adapter reserved for a future officially sanctioned LeetCode API."""

    def __init__(
        self,
        feasibility_checker: SubmissionFeasibilityChecker | None = None,
        secure_auth_configured: bool = False,
        user_explicitly_approved: bool = False,
        safeguards_verified: bool = False,
    ) -> None:
        self.feasibility_checker = feasibility_checker or SubmissionFeasibilityChecker()
        self.secure_auth_configured = secure_auth_configured
        self.user_explicitly_approved = user_explicitly_approved
        self.safeguards_verified = safeguards_verified

    @property
    def source(self) -> SubmissionSource:
        return SubmissionSource.REAL_LEETCODE

    def check_preconditions(self) -> tuple[bool, str, str, FeasibilityReport]:
        report = self.feasibility_checker.check()
        if report.status != FeasibilityStatus.AUTHORIZED_SUBMISSION_AVAILABLE:
            return (
                False,
                report.status.value,
                "; ".join(report.reasons),
                report,
            )
        if not self.secure_auth_configured:
            return (
                False,
                FeasibilityStatus.AUTHORIZATION_REQUIRED.value,
                "Secure officially approved authorization is not configured.",
                report,
            )
        if not self.user_explicitly_approved:
            return (
                False,
                FeasibilityStatus.AUTHORIZATION_REQUIRED.value,
                "Explicit owner approval for real account submission has not been granted.",
                report,
            )
        if not self.safeguards_verified:
            return (
                False,
                FeasibilityStatus.BLOCKED_UNSUPPORTED_SUBMISSION.value,
                "End-to-end safeguards verification has not passed.",
                report,
            )
        return (
            False,
            FeasibilityStatus.BLOCKED_UNSUPPORTED_SUBMISSION.value,
            "No official real submission transport is implemented yet.",
            report,
        )

    def submit(self, request: SubmissionRequest) -> SubmissionReceipt:
        _ok, code, reason, _report = self.check_preconditions()
        return SubmissionReceipt(
            submission_id="",
            submission_source=self.source,
            status=code,
            submitted_at_utc=datetime.now(timezone.utc).isoformat(),
            problem_number=request.problem_number,
            problem_slug=request.problem_slug,
            execution_date=request.execution_date,
            error_code=code,
            error_message=reason,
        )

    def get_verdict(self, submission_id: str) -> RawVerdictPayload:
        return RawVerdictPayload(
            submission_id=submission_id,
            submission_source=self.source,
            raw_status="VERDICT_UNVERIFIED",
            detail="Real LeetCode submission adapter is disabled (BLOCKED_UNSUPPORTED_SUBMISSION).",
            authorized_response_verified=False,
        )
