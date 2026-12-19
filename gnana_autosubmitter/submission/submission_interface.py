"""Submission adapter interface shared by mock and future authorized adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from gnana_autosubmitter.config import SubmissionSource
from gnana_autosubmitter.models import SubmissionReceipt


@dataclass(frozen=True)
class RawVerdictPayload:
    submission_id: str
    submission_source: SubmissionSource
    raw_status: str
    runtime_ms: int | None = None
    memory_kb: int | None = None
    detail: str = ""
    authorized_response_verified: bool = False


class SubmissionAdapter(ABC):
    """Contract allowing future authorized adapters without changing the solver."""

    @property
    @abstractmethod
    def source(self) -> SubmissionSource:
        """Return MOCK_JUDGE or REAL_LEETCODE."""

    @abstractmethod
    def submit(self, request: "SubmissionRequest") -> SubmissionReceipt:
        """Submit Java source code and return a submission receipt."""

    @abstractmethod
    def get_verdict(self, submission_id: str) -> RawVerdictPayload:
        """Retrieve the raw verdict payload for a prior submission identifier."""


# Imported at bottom solely for typing cleanliness without circular import issues.
from gnana_autosubmitter.models import SubmissionRequest  # noqa: E402,F401
