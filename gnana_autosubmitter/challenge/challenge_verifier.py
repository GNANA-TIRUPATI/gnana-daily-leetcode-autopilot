"""Strict date and provenance verifier for daily coding challenges."""

from __future__ import annotations

import re

from gnana_autosubmitter.agent.date_manager import DateManager
from gnana_autosubmitter.config import ExecutionMode, RunStatusCode
from gnana_autosubmitter.models import ChallengeRecord, ChallengeVerificationResult


_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class ChallengeVerifier:
    """Enforces exact Asia/Kolkata date match and verified source provenance."""

    def verify(
        self,
        challenge: ChallengeRecord | None,
        expected_date_ist: str,
        mode: ExecutionMode,
    ) -> ChallengeVerificationResult:
        if not DateManager.is_valid_iso_date(expected_date_ist):
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Invalid expected Asia/Kolkata date: {expected_date_ist!r}",
                expected_date_ist=expected_date_ist,
            )

        if challenge is None:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason="No challenge returned by source provider.",
                expected_date_ist=expected_date_ist,
            )

        if not DateManager.is_valid_iso_date(challenge.challenge_date):
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Challenge has invalid date format: {challenge.challenge_date!r}",
                expected_date_ist=expected_date_ist,
            )

        if challenge.challenge_date < expected_date_ist:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=(
                    f"Stale challenge rejected: challenge date {challenge.challenge_date} "
                    f"is earlier than today (Asia/Kolkata) {expected_date_ist}."
                ),
                expected_date_ist=expected_date_ist,
            )

        if challenge.challenge_date > expected_date_ist:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=(
                    f"Future challenge rejected: challenge date {challenge.challenge_date} "
                    f"is later than today (Asia/Kolkata) {expected_date_ist}."
                ),
                expected_date_ist=expected_date_ist,
            )

        if not challenge.source_verified:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Challenge source {challenge.source!r} is unverified.",
                expected_date_ist=expected_date_ist,
            )

        if mode == ExecutionMode.AUTHORIZED_REAL_MODE and challenge.is_mock_fixture:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason="Mock fixture challenge cannot be used in AUTHORIZED_REAL_MODE.",
                expected_date_ist=expected_date_ist,
            )

        if mode == ExecutionMode.AUTHORIZED_REAL_MODE and challenge.source != "official":
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=(
                    f"Challenge source {challenge.source!r} is not an officially permitted source."
                ),
                expected_date_ist=expected_date_ist,
            )

        if not challenge.title.strip():
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason="Challenge title is missing.",
                expected_date_ist=expected_date_ist,
            )

        if not isinstance(challenge.problem_number, int) or challenge.problem_number <= 0:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Invalid problem number: {challenge.problem_number!r}",
                expected_date_ist=expected_date_ist,
            )

        if not _SLUG_RE.match(challenge.slug):
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Invalid problem slug: {challenge.slug!r}",
                expected_date_ist=expected_date_ist,
            )

        expected_url = f"https://leetcode.com/problems/{challenge.slug}/"
        if challenge.url.rstrip("/") + "/" != expected_url:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Challenge URL {challenge.url!r} does not match expected {expected_url!r}",
                expected_date_ist=expected_date_ist,
            )

        if not challenge.examples:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason="Challenge contains no official examples.",
                expected_date_ist=expected_date_ist,
            )

        return ChallengeVerificationResult(
            verified=True,
            status_code="OK",
            reason="Challenge date, metadata, and provenance verified.",
            expected_date_ist=expected_date_ist,
            challenge=challenge,
        )
