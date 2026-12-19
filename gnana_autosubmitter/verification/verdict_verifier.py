"""VerdictVerifier enforcing all 9 real/mock verdict states and source isolation."""

from __future__ import annotations

import time
from typing import Callable

from gnana_autosubmitter.config import (
    MOCK_SUBMISSION_ID_PREFIX,
    MockVerdict,
    RealVerdict,
    SecurityInvariantError,
    SubmissionSource,
)
from gnana_autosubmitter.models import VerdictResult
from gnana_autosubmitter.submission.submission_interface import (
    RawVerdictPayload,
    SubmissionAdapter,
)


_REAL_VERDICT_SET = frozenset(v.value for v in RealVerdict)
_MOCK_VERDICT_SET = frozenset(v.value for v in MockVerdict)


class VerdictVerifier:
    """Validates verdicts and strictly blocks mock-vs-real confusion."""

    def __init__(
        self,
        max_polls: int = 5,
        poll_interval_sec: float = 0.05,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_polls = max_polls
        self.poll_interval_sec = poll_interval_sec
        self.sleep_fn = sleep_fn

    def classify(self, payload: RawVerdictPayload) -> VerdictResult:
        source = payload.submission_source
        raw = payload.raw_status.strip().upper()
        sub_id = payload.submission_id

        if source == SubmissionSource.MOCK_JUDGE:
            if not sub_id.startswith(MOCK_SUBMISSION_ID_PREFIX):
                raise SecurityInvariantError(
                    f"MOCK_JUDGE submission_id must start with {MOCK_SUBMISSION_ID_PREFIX!r}, got {sub_id!r}"
                )
            if raw in _REAL_VERDICT_SET:
                raise SecurityInvariantError(
                    f"MOCK_JUDGE cannot emit unprefixed real verdict {raw!r}; use MOCK_{raw}."
                )
            normalized = raw if raw in _MOCK_VERDICT_SET else MockVerdict.MOCK_VERDICT_UNVERIFIED.value
            return VerdictResult(
                submission_id=sub_id,
                submission_source=source,
                verdict=normalized,
                verified=normalized != MockVerdict.MOCK_VERDICT_UNVERIFIED.value
                and normalized != MockVerdict.MOCK_PENDING.value,
                is_mock=True,
                raw_status=payload.raw_status,
                runtime_ms=payload.runtime_ms,
                memory_kb=payload.memory_kb,
                detail=payload.detail,
            )

        if source == SubmissionSource.REAL_LEETCODE:
            if sub_id.startswith(MOCK_SUBMISSION_ID_PREFIX):
                raise SecurityInvariantError(
                    "REAL_LEETCODE cannot verify a MOCK-* submission identifier."
                )
            if raw in _MOCK_VERDICT_SET:
                raise SecurityInvariantError(
                    f"REAL_LEETCODE cannot emit mock verdict {raw!r}."
                )
            if raw == RealVerdict.ACCEPTED.value and not payload.authorized_response_verified:
                raise SecurityInvariantError(
                    "Real ACCEPTED verdict rejected because response was not verified by an authorized LeetCode API."
                )
            normalized = raw if raw in _REAL_VERDICT_SET else RealVerdict.VERDICT_UNVERIFIED.value
            return VerdictResult(
                submission_id=sub_id,
                submission_source=source,
                verdict=normalized,
                verified=payload.authorized_response_verified
                and normalized not in {
                    RealVerdict.VERDICT_UNVERIFIED.value,
                    RealVerdict.PENDING.value,
                },
                is_mock=False,
                raw_status=payload.raw_status,
                runtime_ms=payload.runtime_ms,
                memory_kb=payload.memory_kb,
                detail=payload.detail,
            )

        raise SecurityInvariantError(f"Unsupported submission source: {source!r}")

    def verify_with_polling(
        self,
        adapter: SubmissionAdapter,
        submission_id: str,
    ) -> VerdictResult:
        pending_value = (
            MockVerdict.MOCK_PENDING.value
            if adapter.source == SubmissionSource.MOCK_JUDGE
            else RealVerdict.PENDING.value
        )
        unverified_value = (
            MockVerdict.MOCK_VERDICT_UNVERIFIED.value
            if adapter.source == SubmissionSource.MOCK_JUDGE
            else RealVerdict.VERDICT_UNVERIFIED.value
        )

        last_result: VerdictResult | None = None
        for attempt in range(1, self.max_polls + 1):
            payload = adapter.get_verdict(submission_id)
            result = self.classify(payload)
            last_result = VerdictResult(
                submission_id=result.submission_id,
                submission_source=result.submission_source,
                verdict=result.verdict,
                verified=result.verified,
                is_mock=result.is_mock,
                raw_status=result.raw_status,
                runtime_ms=result.runtime_ms,
                memory_kb=result.memory_kb,
                detail=result.detail,
                poll_attempts=attempt,
            )
            if last_result.verdict != pending_value:
                return last_result
            if attempt < self.max_polls:
                self.sleep_fn(self.poll_interval_sec)

        assert last_result is not None
        return VerdictResult(
            submission_id=submission_id,
            submission_source=adapter.source,
            verdict=unverified_value,
            verified=False,
            is_mock=adapter.source == SubmissionSource.MOCK_JUDGE,
            raw_status=last_result.raw_status,
            detail=f"Exceeded {self.max_polls} poll attempt(s) while pending.",
            poll_attempts=self.max_polls,
        )
