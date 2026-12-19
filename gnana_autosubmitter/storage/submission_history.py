"""Separate mock and real submission ledgers with duplicate-submission protection."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from gnana_autosubmitter.config import (
    MOCK_SUBMISSION_ID_PREFIX,
    SecurityInvariantError,
    SubmissionSource,
)


class SubmissionHistoryStore:
    """Tracks mock and real submissions separately and prevents duplicate submissions."""

    def __init__(self, state_dir: Path) -> None:
        self.state_dir = state_dir
        self.mock_path = state_dir / "history" / "mock" / "submission_history.jsonl"
        self.real_path = state_dir / "history" / "real" / "submission_history.jsonl"

    def _path_for_source(self, source: SubmissionSource) -> Path:
        if source == SubmissionSource.MOCK_JUDGE:
            return self.mock_path
        if source == SubmissionSource.REAL_LEETCODE:
            return self.real_path
        raise SecurityInvariantError(f"Unsupported submission source: {source!r}")

    @staticmethod
    def hash_source(java_source: str) -> str:
        return hashlib.sha256(java_source.encode("utf-8")).hexdigest()[:16]

    def has_submission(
        self,
        source: SubmissionSource,
        execution_date: str,
        problem_number: int,
        accepted_only: bool = False,
    ) -> bool:
        for entry in self._read(self._path_for_source(source)):
            if (
                entry.get("date") == execution_date
                and entry.get("problem_number") == problem_number
            ):
                if not accepted_only:
                    return True
                verdict = str(entry.get("verdict", ""))
                if verdict in {"MOCK_ACCEPTED", "ACCEPTED"}:
                    return True
        return False

    def record(
        self,
        source: SubmissionSource,
        execution_date: str,
        problem_number: int,
        problem_slug: str,
        submission_id: str,
        verdict: str,
        java_source: str,
        recorded_at_utc: str,
    ) -> Path:
        if source == SubmissionSource.MOCK_JUDGE:
            if not submission_id.startswith(MOCK_SUBMISSION_ID_PREFIX):
                raise SecurityInvariantError(
                    f"MOCK_JUDGE submission ID must start with {MOCK_SUBMISSION_ID_PREFIX!r}"
                )
            if not verdict.startswith("MOCK_"):
                raise SecurityInvariantError(
                    f"MOCK_JUDGE verdict must start with 'MOCK_', got {verdict!r}"
                )
        elif source == SubmissionSource.REAL_LEETCODE:
            if submission_id.startswith(MOCK_SUBMISSION_ID_PREFIX):
                raise SecurityInvariantError(
                    "REAL_LEETCODE cannot record a MOCK-* submission ID."
                )
            if verdict.startswith("MOCK_"):
                raise SecurityInvariantError(
                    "REAL_LEETCODE cannot record a MOCK_* verdict."
                )

        path = self._path_for_source(source)
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "date": execution_date,
            "problem_number": problem_number,
            "problem_slug": problem_slug,
            "submission_source": source.value,
            "submission_id": submission_id,
            "verdict": verdict,
            "source_sha256_prefix": self.hash_source(java_source),
            "recorded_at_utc": recorded_at_utc,
        }
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        return path

    def read_mock(self) -> list[dict[str, Any]]:
        return self._read(self.mock_path)

    def read_real(self) -> list[dict[str, Any]]:
        return self._read(self.real_path)

    @staticmethod
    def _read(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        items: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                items.append(json.loads(line))
        return items
