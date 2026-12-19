"""DailyChallengeResolver with pluggable, policy-compliant challenge providers."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from gnana_autosubmitter.agent.date_manager import DateManager
from gnana_autosubmitter.challenge.challenge_verifier import ChallengeVerifier
from gnana_autosubmitter.config import ExecutionMode, RunStatusCode
from gnana_autosubmitter.models import (
    ChallengeRecord,
    ChallengeVerificationResult,
    ExampleCase,
    ParameterSpec,
    ProblemSignature,
)


class ChallengeSourceUnavailableError(RuntimeError):
    """Raised when no permitted challenge source can supply today's challenge."""


def load_challenge_from_dict(
    raw: dict[str, Any],
    override_date: str | None = None,
) -> ChallengeRecord:
    """Deserialize a challenge specification dict into a validated ChallengeRecord."""
    sig_raw = raw["signature"]
    params = tuple(
        ParameterSpec(
            name=p["name"],
            java_type=p["java_type"],
            min_value=p.get("min_value"),
            max_value=p.get("max_value"),
            min_length=p.get("min_length"),
            max_length=p.get("max_length"),
        )
        for p in sig_raw["parameters"]
    )
    signature = ProblemSignature(
        class_name=sig_raw.get("class_name", "Solution"),
        method_name=sig_raw["method_name"],
        return_java_type=sig_raw["return_java_type"],
        parameters=params,
    )
    examples = tuple(
        ExampleCase(
            name=ex["name"],
            args=ex["args"],
            expected=ex["expected"],
            explanation=ex.get("explanation", ""),
            origin=ex.get("origin", "example"),
        )
        for ex in raw.get("examples", [])
    )
    hidden = tuple(
        ExampleCase(
            name=ex["name"],
            args=ex["args"],
            expected=ex["expected"],
            explanation=ex.get("explanation", ""),
            origin="hidden_mock_judge",
        )
        for ex in raw.get("hidden_tests", [])
    )
    return ChallengeRecord(
        challenge_date=override_date if override_date is not None else raw["challenge_date"],
        title=raw["title"],
        problem_number=int(raw["problem_number"]),
        slug=raw["slug"],
        url=raw["url"],
        difficulty=raw.get("difficulty", "Unknown"),
        source=raw.get("source", "unverified"),
        source_verified=bool(raw.get("source_verified", False)),
        problem_statement=raw.get("problem_statement", ""),
        input_format=raw.get("input_format", ""),
        output_format=raw.get("output_format", ""),
        constraints=tuple(raw.get("constraints", [])),
        examples=examples,
        signature=signature,
        problem_type=raw["problem_type"],
        is_mock_fixture=bool(raw.get("is_mock_fixture", False)),
        hints=tuple(raw.get("hints", [])),
        edge_case_notes=tuple(raw.get("edge_case_notes", [])),
        hidden_tests=hidden,
    )


class ChallengeSourceProvider(ABC):
    """Interface for daily challenge providers."""

    @abstractmethod
    def fetch_daily_challenge(self, date_ist: str) -> ChallengeRecord:
        """Return the challenge assigned strictly to date_ist (YYYY-MM-DD)."""


class VerifiedOfficialChallengeProvider(ChallengeSourceProvider):
    """Placeholder for a future officially permitted LeetCode API source.

    Does NOT scrape leetcode.com or call undocumented private GraphQL endpoints.
    """

    def fetch_daily_challenge(self, date_ist: str) -> ChallengeRecord:
        raise ChallengeSourceUnavailableError(
            "NO_OFFICIALLY_PERMITTED_SOURCE: LeetCode provides no official public API or "
            "RSS feed for the Daily Challenge. Scraping and internal /graphql queries are "
            "disabled by policy (BLOCKED_UNSUPPORTED_SUBMISSION)."
        )


class FixtureChallengeProvider(ChallengeSourceProvider):
    """Reads clearly labelled MOCK_FIXTURE challenge JSON files for testing.

    Never claims mock fixtures are live official LeetCode daily assignments.
    """

    def __init__(
        self,
        fixture_dir: Path,
        fixture_file: str | None = None,
        bind_date_to_request: bool = True,
    ) -> None:
        self.fixture_dir = fixture_dir
        self.fixture_file = fixture_file
        self.bind_date_to_request = bind_date_to_request

    def fetch_daily_challenge(self, date_ist: str) -> ChallengeRecord:
        if not self.fixture_dir.exists():
            raise ChallengeSourceUnavailableError(
                f"Mock fixture directory not found: {self.fixture_dir}"
            )
        if self.fixture_file is not None:
            candidate = self.fixture_dir / self.fixture_file
            if not candidate.exists():
                raise ChallengeSourceUnavailableError(
                    f"Mock fixture file not found: {candidate}"
                )
            raw = json.loads(candidate.read_text(encoding="utf-8"))
            override = date_ist if self.bind_date_to_request else None
            return load_challenge_from_dict(raw, override_date=override)

        # Deterministic selection across available mock fixtures by date ordinal.
        files = sorted(self.fixture_dir.glob("*.json"))
        if not files:
            raise ChallengeSourceUnavailableError(
                f"No mock fixture JSON files found in {self.fixture_dir}"
            )
        # First check for an exact explicit date match in fixture files.
        for path in files:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if raw.get("challenge_date") == date_ist:
                return load_challenge_from_dict(raw)

        if not self.bind_date_to_request:
            raise ChallengeSourceUnavailableError(
                f"No fixture matching exact date {date_ist} in {self.fixture_dir}"
            )

        idx = sum(ord(ch) for ch in date_ist) % len(files)
        raw = json.loads(files[idx].read_text(encoding="utf-8"))
        return load_challenge_from_dict(raw, override_date=date_ist)


class StaticChallengeProvider(ChallengeSourceProvider):
    """In-memory provider used for unit/integration tests."""

    def __init__(self, challenge: ChallengeRecord | None = None, error: Exception | None = None):
        self._challenge = challenge
        self._error = error

    def fetch_daily_challenge(self, date_ist: str) -> ChallengeRecord:
        if self._error is not None:
            raise self._error
        if self._challenge is None:
            raise ChallengeSourceUnavailableError(
                f"No challenge available for date {date_ist}"
            )
        return self._challenge


class DailyChallengeResolver:
    """Resolves and strictly verifies today's official (or mock-fixture) challenge."""

    def __init__(
        self,
        date_manager: DateManager,
        provider: ChallengeSourceProvider,
        verifier: ChallengeVerifier | None = None,
    ) -> None:
        self.date_manager = date_manager
        self.provider = provider
        self.verifier = verifier or ChallengeVerifier()

    def resolve(
        self,
        mode: ExecutionMode,
        expected_date_ist: str | None = None,
    ) -> ChallengeVerificationResult:
        target_date = expected_date_ist or self.date_manager.today_ist()
        try:
            challenge = self.provider.fetch_daily_challenge(target_date)
        except Exception as exc:
            return ChallengeVerificationResult(
                verified=False,
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                reason=f"Challenge source unavailable: {type(exc).__name__}: {exc}",
                expected_date_ist=target_date,
            )
        return self.verifier.verify(challenge, expected_date_ist=target_date, mode=mode)
