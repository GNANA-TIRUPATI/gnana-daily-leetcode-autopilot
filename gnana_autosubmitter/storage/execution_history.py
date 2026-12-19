"""Separate mock and real daily execution history stores."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from gnana_autosubmitter.config import (
    ExecutionMode,
    MOCK_SUBMISSION_ID_PREFIX,
    SecurityInvariantError,
    SubmissionSource,
)
from gnana_autosubmitter.models import ExecutionReport
from gnana_autosubmitter.monitoring.security import SecretRedactor


class ExecutionHistoryStore:
    """Stores execution reports in strictly separated mock and real JSONL ledgers."""

    def __init__(
        self,
        state_dir: Path,
        redactor: SecretRedactor | None = None,
    ) -> None:
        self.state_dir = state_dir
        self.redactor = redactor or SecretRedactor()
        self.mock_path = state_dir / "history" / "mock" / "execution_history.jsonl"
        self.real_path = state_dir / "history" / "real" / "execution_history.jsonl"

    def _target_path(self, mode: str) -> Path:
        if mode == ExecutionMode.DEVELOPMENT_MOCK_MODE.value:
            return self.mock_path
        if mode == ExecutionMode.AUTHORIZED_REAL_MODE.value:
            return self.real_path
        raise SecurityInvariantError(f"Unknown execution mode for history store: {mode!r}")

    def record(self, report: ExecutionReport) -> Path:
        # Hard isolation checks before persisting.
        if report.execution_mode == ExecutionMode.DEVELOPMENT_MOCK_MODE.value:
            if report.submission_source == SubmissionSource.REAL_LEETCODE.value:
                raise SecurityInvariantError(
                    "DEVELOPMENT_MOCK_MODE report cannot record REAL_LEETCODE source."
                )
            if report.verdict and not report.verdict.startswith("MOCK_"):
                raise SecurityInvariantError(
                    f"DEVELOPMENT_MOCK_MODE report cannot record non-mock verdict {report.verdict!r}."
                )
        elif report.execution_mode == ExecutionMode.AUTHORIZED_REAL_MODE.value:
            if report.submission_source == SubmissionSource.MOCK_JUDGE.value:
                raise SecurityInvariantError(
                    "AUTHORIZED_REAL_MODE report cannot record MOCK_JUDGE source."
                )
            if report.submission_id.startswith(MOCK_SUBMISSION_ID_PREFIX):
                raise SecurityInvariantError(
                    "AUTHORIZED_REAL_MODE report cannot record MOCK-* submission ID."
                )
            if report.verdict.startswith("MOCK_"):
                raise SecurityInvariantError(
                    "AUTHORIZED_REAL_MODE report cannot record MOCK_* verdict."
                )

        path = self._target_path(report.execution_mode)
        path.parent.mkdir(parents=True, exist_ok=True)
        safe_dict = self.redactor.redact_obj(report.to_dict())
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(safe_dict, sort_keys=True) + "\n")
        return path

    def read_mock(self) -> list[dict[str, Any]]:
        return self._read(self.mock_path)

    def read_real(self) -> list[dict[str, Any]]:
        return self._read(self.real_path)

    @staticmethod
    def _read(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        entries: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                entries.append(json.loads(line))
        return entries
