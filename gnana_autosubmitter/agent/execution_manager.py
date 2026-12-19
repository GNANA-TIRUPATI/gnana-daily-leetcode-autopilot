"""ExecutionManager enforcing strict mode boundaries and run ID generation."""

from __future__ import annotations

import uuid

from gnana_autosubmitter.config import (
    ExecutionMode,
    FeasibilityStatus,
    ModeTransitionError,
)
from gnana_autosubmitter.models import FeasibilityReport


class ExecutionManager:
    """Manages execution run lifecycle and prohibits silent mock->real mode switching."""

    def __init__(self, initial_mode: ExecutionMode = ExecutionMode.DEVELOPMENT_MOCK_MODE) -> None:
        self._mode = initial_mode

    @property
    def mode(self) -> ExecutionMode:
        return self._mode

    @staticmethod
    def new_run_id() -> str:
        return f"run-{uuid.uuid4().hex[:12]}"

    def request_mode_transition(
        self,
        target_mode: ExecutionMode,
        feasibility: FeasibilityReport,
        explicit_user_approval: bool = False,
        secure_auth_configured: bool = False,
        safeguards_passed: bool = False,
    ) -> ExecutionMode:
        if target_mode == self._mode:
            return self._mode
        if (
            self._mode == ExecutionMode.DEVELOPMENT_MOCK_MODE
            and target_mode == ExecutionMode.AUTHORIZED_REAL_MODE
        ):
            if feasibility.status != FeasibilityStatus.AUTHORIZED_SUBMISSION_AVAILABLE:
                raise ModeTransitionError(
                    f"Cannot switch to AUTHORIZED_REAL_MODE: feasibility is {feasibility.status.value}."
                )
            if not (explicit_user_approval and secure_auth_configured and safeguards_passed):
                raise ModeTransitionError(
                    "Cannot switch to AUTHORIZED_REAL_MODE without explicit user approval, "
                    "secure authorization, and verified safeguards."
                )
        self._mode = target_mode
        return self._mode
