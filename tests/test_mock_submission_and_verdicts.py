"""Simulated tests for Scenarios 8-14: mock auth, mock judge verdicts, retries, duplicates."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from gnana_autosubmitter.agent.date_manager import DateManager
from gnana_autosubmitter.agent.orchestrator import DailyExecutionOrchestrator
from gnana_autosubmitter.challenge.daily_challenge_resolver import (
    DailyChallengeResolver,
    StaticChallengeProvider,
    load_challenge_from_dict,
)
from gnana_autosubmitter.config import (
    ExecutionMode,
    FeasibilityStatus,
    MockVerdict,
    RunStatusCode,
    RuntimeConfig,
    SecurityInvariantError,
    SubmissionSource,
)
from gnana_autosubmitter.intelligence.algorithm_planner import AlgorithmPlanner
from gnana_autosubmitter.intelligence.java_solution_engine import JavaSolutionEngine
from gnana_autosubmitter.intelligence.problem_analyzer import ProblemAnalyzer
from gnana_autosubmitter.models import SubmissionRequest
from gnana_autosubmitter.monitoring.execution_logger import ExecutionLogger
from gnana_autosubmitter.monitoring.failure_handler import FailureHandler, RetryPolicy
from gnana_autosubmitter.monitoring.security import RateLimiter, SecretRedactor
from gnana_autosubmitter.storage.execution_history import ExecutionHistoryStore
from gnana_autosubmitter.storage.submission_history import SubmissionHistoryStore
from gnana_autosubmitter.submission.authorized_submission_adapter import (
    AuthorizedSubmissionAdapter,
)
from gnana_autosubmitter.submission.feasibility import SubmissionFeasibilityChecker
from gnana_autosubmitter.submission.mock_auth import (
    MockAuthenticationError,
    MockAuthService,
    MockCredentials,
    MockSessionExpiredError,
    generate_dummy_credentials,
)
from gnana_autosubmitter.submission.mock_judge import MockFaultScenario, MockJudgeServer
from gnana_autosubmitter.submission.mock_submission_adapter import MockSubmissionAdapter
from gnana_autosubmitter.submission.submission_interface import RawVerdictPayload
from gnana_autosubmitter.testing.validation_engine import JavaTestEngine
from gnana_autosubmitter.verification.verdict_verifier import VerdictVerifier


FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "mock_challenges"


def _build_env(
    tmp_path: Path,
    fault: MockFaultScenario = MockFaultScenario.NONE,
    force_auth_failure: bool = False,
    date_ist: str = "2026-12-19",
    max_polls: int = 5,
):
    raw = json.loads((FIXTURE_DIR / "0001_two_sum.json").read_text(encoding="utf-8"))
    challenge = load_challenge_from_dict(raw, override_date=date_ist)
    dt = datetime.strptime(date_ist, "%Y-%m-%d").replace(hour=1, minute=30, tzinfo=timezone.utc)
    dm = DateManager(clock=lambda: dt)
    redactor = SecretRedactor()
    exec_hist = ExecutionHistoryStore(tmp_path / "state", redactor=redactor)
    sub_hist = SubmissionHistoryStore(tmp_path / "state")
    logger = ExecutionLogger(tmp_path / "state" / "logs" / "audit.jsonl", redactor=redactor)
    auth = MockAuthService(redactor=redactor, force_auth_failure=force_auth_failure)
    test_engine = JavaTestEngine()
    judge = MockJudgeServer(test_engine=test_engine, fault_scenario=fault)
    fh = FailureHandler(
        redactor=redactor,
        retry_policy=RetryPolicy(max_attempts=3, base_delay_sec=0.0, max_delay_sec=0.0),
        sleep_fn=lambda _s: None,
    )
    rl = RateLimiter(max_per_day=10, min_cooldown_sec=0.0)
    adapter = MockSubmissionAdapter(
        auth_service=auth,
        judge_server=judge,
        submission_history=sub_hist,
        rate_limiter=rl,
        failure_handler=fh,
        current_date_ist_provider=dm.today_ist,
    )
    cfg = RuntimeConfig(
        execution_mode=ExecutionMode.DEVELOPMENT_MOCK_MODE,
        state_dir=tmp_path / "state",
        reports_dir=tmp_path / "reports",
        fixture_dir=FIXTURE_DIR,
    )
    orch = DailyExecutionOrchestrator(
        config=cfg,
        date_manager=dm,
        challenge_resolver=DailyChallengeResolver(dm, StaticChallengeProvider(challenge=challenge)),
        feasibility_checker=SubmissionFeasibilityChecker(),
        problem_analyzer=ProblemAnalyzer(),
        algorithm_planner=AlgorithmPlanner(),
        solution_engine=JavaSolutionEngine(),
        test_engine=test_engine,
        submission_adapter=adapter,
        verdict_verifier=VerdictVerifier(max_polls=max_polls, poll_interval_sec=0.0, sleep_fn=lambda _s: None),
        execution_history=exec_hist,
        submission_history=sub_hist,
        logger=logger,
        mock_judge=judge,
    )
    return orch, exec_hist, sub_hist, judge, auth


def test_scenario_08_mock_accepted_and_pending_polling(tmp_path: Path) -> None:
    orch, exec_hist, sub_hist, _judge, _auth = _build_env(
        tmp_path, fault=MockFaultScenario.PENDING_THEN_ACCEPTED
    )
    report = orch.run_daily()
    assert report.status_code == RunStatusCode.COMPLETED_MOCK.value
    assert report.execution_mode == ExecutionMode.DEVELOPMENT_MOCK_MODE.value
    assert report.feasibility_status == FeasibilityStatus.BLOCKED_UNSUPPORTED_SUBMISSION.value
    assert report.submission_source == SubmissionSource.MOCK_JUDGE.value
    assert report.submission_id.startswith("MOCK-")
    assert report.verdict == MockVerdict.MOCK_ACCEPTED.value
    assert report.compilation == "PASS"
    assert report.test_results == "PASS"
    assert len(exec_hist.read_mock()) == 1
    assert exec_hist.read_real() == []
    assert len(sub_hist.read_mock()) == 1
    assert sub_hist.read_real() == []


@pytest.mark.parametrize(
    ("fault", "expected_verdict"),
    [
        (MockFaultScenario.WRONG_ANSWER, MockVerdict.MOCK_WRONG_ANSWER.value),
        (MockFaultScenario.RUNTIME_ERROR, MockVerdict.MOCK_RUNTIME_ERROR.value),
        (MockFaultScenario.TIME_LIMIT_EXCEEDED, MockVerdict.MOCK_TIME_LIMIT_EXCEEDED.value),
        (MockFaultScenario.MEMORY_LIMIT_EXCEEDED, MockVerdict.MOCK_MEMORY_LIMIT_EXCEEDED.value),
        (MockFaultScenario.COMPILATION_ERROR, MockVerdict.MOCK_COMPILATION_ERROR.value),
        (MockFaultScenario.PENDING_FOREVER, MockVerdict.MOCK_VERDICT_UNVERIFIED.value),
    ],
)
def test_scenarios_09_to_11_mock_error_verdicts(
    tmp_path: Path, fault: MockFaultScenario, expected_verdict: str
) -> None:
    orch, _eh, _sh, _judge, _auth = _build_env(tmp_path, fault=fault, max_polls=2)
    report = orch.run_daily()
    assert report.submission_source == SubmissionSource.MOCK_JUDGE.value
    assert report.submission_id.startswith("MOCK-")
    assert report.verdict == expected_verdict


def test_scenario_12_network_failure_retry_and_exhaustion(tmp_path: Path) -> None:
    # Transient failure recovers cleanly via bounded retry.
    orch_ok, _eh1, _sh1, _j1, _a1 = _build_env(
        tmp_path / "transient", fault=MockFaultScenario.NETWORK_FAILURE_ONCE
    )
    report_ok = orch_ok.run_daily()
    assert report_ok.verdict == MockVerdict.MOCK_ACCEPTED.value

    # Persistent failure stops cleanly with MOCK_SUBMISSION_FAILED.
    orch_fail, _eh2, _sh2, _j2, _a2 = _build_env(
        tmp_path / "persistent", fault=MockFaultScenario.NETWORK_FAILURE_ALWAYS
    )
    report_fail = orch_fail.run_daily()
    assert report_fail.status_code == "NETWORK_FAILURE"
    assert report_fail.verdict == MockVerdict.MOCK_SUBMISSION_FAILED.value
    assert report_fail.submission_id == ""


def test_scenario_13_duplicate_submission_prevented(tmp_path: Path) -> None:
    orch, _eh, sub_hist, _judge, _auth = _build_env(tmp_path)
    first = orch.run_daily()
    second = orch.run_daily()
    assert first.verdict == MockVerdict.MOCK_ACCEPTED.value
    assert second.status_code == RunStatusCode.DUPLICATE_SUBMISSION_BLOCKED.value
    assert len(sub_hist.read_mock()) == 1


def test_scenario_14_mock_auth_failure_and_session_expiry(tmp_path: Path) -> None:
    orch, _eh, sub_hist, _judge, _auth = _build_env(tmp_path, force_auth_failure=True)
    report = orch.run_daily()
    assert report.status_code == RunStatusCode.AUTH_FAILED.value
    assert report.verdict == MockVerdict.MOCK_SUBMISSION_FAILED.value
    assert sub_hist.read_mock() == []

    # Verify session expiration detection & re-authentication with fake clock.
    now = [100.0]
    auth = MockAuthService(session_ttl_sec=10.0, clock=lambda: now[0])
    session = auth.authenticate(auth.default_dummy_credentials)
    auth.validate_session(session)
    now[0] = 111.0
    with pytest.raises(MockSessionExpiredError):
        auth.validate_session(session)

    # Wrong dummy credentials rejected.
    other = generate_dummy_credentials()
    with pytest.raises(MockAuthenticationError):
        auth.authenticate(other)

    # Non-mock password prefix rejected by MockCredentials.
    from gnana_autosubmitter.monitoring.security import MaskedSecret

    with pytest.raises(ValueError):
        MockCredentials(username="real_user", password=MaskedSecret("p", "not_a_mock_secret"))


def test_verdict_verifier_blocks_mock_real_confusion() -> None:
    verifier = VerdictVerifier()

    # MOCK_JUDGE cannot emit unprefixed ACCEPTED.
    with pytest.raises(SecurityInvariantError):
        verifier.classify(
            RawVerdictPayload(
                submission_id="MOCK-000001",
                submission_source=SubmissionSource.MOCK_JUDGE,
                raw_status="ACCEPTED",
            )
        )

    # REAL_LEETCODE cannot accept MOCK-* ID.
    with pytest.raises(SecurityInvariantError):
        verifier.classify(
            RawVerdictPayload(
                submission_id="MOCK-000001",
                submission_source=SubmissionSource.REAL_LEETCODE,
                raw_status="ACCEPTED",
                authorized_response_verified=True,
            )
        )

    # REAL_LEETCODE cannot accept unverified ACCEPTED.
    with pytest.raises(SecurityInvariantError):
        verifier.classify(
            RawVerdictPayload(
                submission_id="123456789",
                submission_source=SubmissionSource.REAL_LEETCODE,
                raw_status="ACCEPTED",
                authorized_response_verified=False,
            )
        )


def test_authorized_real_adapter_remains_blocked_even_with_approval_flags() -> None:
    adapter = AuthorizedSubmissionAdapter(
        feasibility_checker=SubmissionFeasibilityChecker(),
        secure_auth_configured=True,
        user_explicitly_approved=True,
        safeguards_verified=True,
    )
    receipt = adapter.submit(
        SubmissionRequest(
            execution_date="2026-12-19",
            problem_number=1,
            problem_slug="two-sum",
            problem_url="https://leetcode.com/problems/two-sum/",
            language="Java",
            java_source="class Solution {}",
            execution_mode=ExecutionMode.AUTHORIZED_REAL_MODE,
        )
    )
    assert receipt.submission_id == ""
    assert receipt.error_code == FeasibilityStatus.BLOCKED_UNSUPPORTED_SUBMISSION.value
