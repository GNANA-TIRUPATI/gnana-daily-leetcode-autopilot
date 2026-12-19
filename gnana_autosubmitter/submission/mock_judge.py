"""Simulated judge server strictly isolated from real LeetCode."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from gnana_autosubmitter.config import (
    MOCK_SUBMISSION_ID_PREFIX,
    MockVerdict,
    SubmissionSource,
)
from gnana_autosubmitter.models import ChallengeRecord, SubmissionRequest
from gnana_autosubmitter.monitoring.failure_handler import TransientNetworkError
from gnana_autosubmitter.submission.submission_interface import RawVerdictPayload
from gnana_autosubmitter.testing.validation_engine import JavaTestEngine


class MockFaultScenario(str, Enum):
    NONE = "NONE"
    WRONG_ANSWER = "WRONG_ANSWER"
    RUNTIME_ERROR = "RUNTIME_ERROR"
    TIME_LIMIT_EXCEEDED = "TIME_LIMIT_EXCEEDED"
    MEMORY_LIMIT_EXCEEDED = "MEMORY_LIMIT_EXCEEDED"
    COMPILATION_ERROR = "COMPILATION_ERROR"
    NETWORK_FAILURE_ONCE = "NETWORK_FAILURE_ONCE"
    NETWORK_FAILURE_ALWAYS = "NETWORK_FAILURE_ALWAYS"
    PENDING_THEN_ACCEPTED = "PENDING_THEN_ACCEPTED"
    PENDING_FOREVER = "PENDING_FOREVER"


@dataclass
class _MockSubmissionEntry:
    submission_id: str
    final_status: str
    detail: str
    runtime_ms: int | None
    memory_kb: int | None
    pending_polls_remaining: int = 0


class MockJudgeServer:
    """In-memory mock judge that compiles/runs Java code and supports fault injection."""

    def __init__(
        self,
        test_engine: JavaTestEngine | None = None,
        fault_scenario: MockFaultScenario = MockFaultScenario.NONE,
    ) -> None:
        self.test_engine = test_engine or JavaTestEngine()
        self.fault_scenario = fault_scenario
        self._counter = 0
        self._network_failures_remaining = (
            1 if fault_scenario == MockFaultScenario.NETWORK_FAILURE_ONCE else 0
        )
        self._challenges: dict[int, ChallengeRecord] = {}
        self._submissions: dict[str, _MockSubmissionEntry] = {}

    def register_challenge(self, challenge: ChallengeRecord) -> None:
        self._challenges[challenge.problem_number] = challenge

    def set_fault_scenario(self, scenario: MockFaultScenario) -> None:
        self.fault_scenario = scenario
        self._network_failures_remaining = (
            1 if scenario == MockFaultScenario.NETWORK_FAILURE_ONCE else 0
        )

    def _next_id(self) -> str:
        self._counter += 1
        return f"{MOCK_SUBMISSION_ID_PREFIX}{self._counter:06d}"

    def accept_submission(self, request: SubmissionRequest) -> str:
        if self.fault_scenario == MockFaultScenario.NETWORK_FAILURE_ALWAYS:
            raise TransientNetworkError("Simulated mock judge network outage.")
        if self._network_failures_remaining > 0:
            self._network_failures_remaining -= 1
            raise TransientNetworkError("Simulated transient mock judge network failure.")

        sub_id = self._next_id()
        scenario = self.fault_scenario

        if scenario == MockFaultScenario.WRONG_ANSWER:
            entry = _MockSubmissionEntry(
                submission_id=sub_id,
                final_status=MockVerdict.MOCK_WRONG_ANSWER.value,
                detail="Simulated Wrong Answer verdict from MOCK_JUDGE.",
                runtime_ms=12,
                memory_kb=42100,
            )
        elif scenario == MockFaultScenario.RUNTIME_ERROR:
            entry = _MockSubmissionEntry(
                submission_id=sub_id,
                final_status=MockVerdict.MOCK_RUNTIME_ERROR.value,
                detail="Simulated ArrayIndexOutOfBoundsException from MOCK_JUDGE.",
                runtime_ms=None,
                memory_kb=None,
            )
        elif scenario == MockFaultScenario.TIME_LIMIT_EXCEEDED:
            entry = _MockSubmissionEntry(
                submission_id=sub_id,
                final_status=MockVerdict.MOCK_TIME_LIMIT_EXCEEDED.value,
                detail="Simulated Time Limit Exceeded from MOCK_JUDGE.",
                runtime_ms=None,
                memory_kb=None,
            )
        elif scenario == MockFaultScenario.MEMORY_LIMIT_EXCEEDED:
            entry = _MockSubmissionEntry(
                submission_id=sub_id,
                final_status=MockVerdict.MOCK_MEMORY_LIMIT_EXCEEDED.value,
                detail="Simulated Memory Limit Exceeded from MOCK_JUDGE.",
                runtime_ms=None,
                memory_kb=524288,
            )
        elif scenario == MockFaultScenario.COMPILATION_ERROR:
            entry = _MockSubmissionEntry(
                submission_id=sub_id,
                final_status=MockVerdict.MOCK_COMPILATION_ERROR.value,
                detail="Simulated Compilation Error from MOCK_JUDGE.",
                runtime_ms=None,
                memory_kb=None,
            )
        elif scenario == MockFaultScenario.PENDING_FOREVER:
            entry = _MockSubmissionEntry(
                submission_id=sub_id,
                final_status=MockVerdict.MOCK_ACCEPTED.value,
                detail="Simulated stuck queue in MOCK_JUDGE.",
                runtime_ms=None,
                memory_kb=None,
                pending_polls_remaining=999,
            )
        else:
            # Actually compile and evaluate submitted Java source against mock challenge tests.
            challenge = self._challenges.get(request.problem_number)
            if challenge is None:
                entry = _MockSubmissionEntry(
                    submission_id=sub_id,
                    final_status=MockVerdict.MOCK_SUBMISSION_FAILED.value,
                    detail=f"Mock judge has no registered challenge #{request.problem_number}.",
                    runtime_ms=None,
                    memory_kb=None,
                )
            else:
                from gnana_autosubmitter.models import JavaSolution

                judge_cases = list(challenge.examples) + list(challenge.hidden_tests)
                sol = JavaSolution(
                    class_name=challenge.signature.class_name,
                    method_name=challenge.signature.method_name,
                    java_source=request.java_source,
                    java_version=self.test_engine.compiler.javac_version,
                    time_complexity="",
                    space_complexity="",
                    algorithm_name="submitted",
                    attempt=1,
                    overflow_safe=True,
                )
                passed, _comp, results, diag = self.test_engine.run_once(
                    challenge, sol, judge_cases
                )
                if passed:
                    runtime_ms = sum(r.duration_ms for r in results)
                    entry = _MockSubmissionEntry(
                        submission_id=sub_id,
                        final_status=MockVerdict.MOCK_ACCEPTED.value,
                        detail=f"Simulated MOCK_JUDGE passed {len(results)}/{len(judge_cases)} test(s).",
                        runtime_ms=runtime_ms,
                        memory_kb=41000,
                        pending_polls_remaining=(
                            2 if scenario == MockFaultScenario.PENDING_THEN_ACCEPTED else 0
                        ),
                    )
                elif diag.startswith("COMPILATION_ERROR"):
                    entry = _MockSubmissionEntry(
                        submission_id=sub_id,
                        final_status=MockVerdict.MOCK_COMPILATION_ERROR.value,
                        detail=diag[:300],
                        runtime_ms=None,
                        memory_kb=None,
                    )
                elif diag.startswith("TIME_LIMIT_EXCEEDED"):
                    entry = _MockSubmissionEntry(
                        submission_id=sub_id,
                        final_status=MockVerdict.MOCK_TIME_LIMIT_EXCEEDED.value,
                        detail=diag[:300],
                        runtime_ms=None,
                        memory_kb=None,
                    )
                elif "ERROR" in diag or "RUNTIME_ERROR" in diag:
                    entry = _MockSubmissionEntry(
                        submission_id=sub_id,
                        final_status=MockVerdict.MOCK_RUNTIME_ERROR.value,
                        detail=diag[:300],
                        runtime_ms=None,
                        memory_kb=None,
                    )
                else:
                    entry = _MockSubmissionEntry(
                        submission_id=sub_id,
                        final_status=MockVerdict.MOCK_WRONG_ANSWER.value,
                        detail=diag[:300],
                        runtime_ms=None,
                        memory_kb=None,
                    )

        self._submissions[sub_id] = entry
        return sub_id

    def fetch_verdict(self, submission_id: str) -> RawVerdictPayload:
        entry = self._submissions.get(submission_id)
        if entry is None:
            return RawVerdictPayload(
                submission_id=submission_id,
                submission_source=SubmissionSource.MOCK_JUDGE,
                raw_status=MockVerdict.MOCK_VERDICT_UNVERIFIED.value,
                detail=f"Unknown mock submission ID: {submission_id}",
                authorized_response_verified=False,
            )
        if entry.pending_polls_remaining > 0:
            entry.pending_polls_remaining -= 1
            return RawVerdictPayload(
                submission_id=submission_id,
                submission_source=SubmissionSource.MOCK_JUDGE,
                raw_status=MockVerdict.MOCK_PENDING.value,
                detail="MOCK_JUDGE evaluation in progress.",
                authorized_response_verified=False,
            )
        return RawVerdictPayload(
            submission_id=submission_id,
            submission_source=SubmissionSource.MOCK_JUDGE,
            raw_status=entry.final_status,
            runtime_ms=entry.runtime_ms,
            memory_kb=entry.memory_kb,
            detail=entry.detail,
            authorized_response_verified=False,
        )
