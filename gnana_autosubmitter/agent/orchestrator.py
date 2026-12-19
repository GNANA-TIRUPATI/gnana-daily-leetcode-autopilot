"""DailyExecutionOrchestrator: executes the complete 12-step autonomous pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from gnana_autosubmitter.agent.date_manager import DateManager
from gnana_autosubmitter.agent.execution_manager import ExecutionManager
from gnana_autosubmitter.challenge.daily_challenge_resolver import DailyChallengeResolver
from gnana_autosubmitter.config import (
    ExecutionMode,
    FeasibilityStatus,
    MockVerdict,
    RunStatusCode,
    RuntimeConfig,
    SubmissionSource,
)
from gnana_autosubmitter.intelligence.algorithm_planner import AlgorithmPlanner
from gnana_autosubmitter.intelligence.java_solution_engine import JavaSolutionEngine
from gnana_autosubmitter.intelligence.problem_analyzer import ProblemAnalyzer
from gnana_autosubmitter.models import ExecutionReport, SubmissionRequest
from gnana_autosubmitter.monitoring.execution_logger import ExecutionLogger
from gnana_autosubmitter.monitoring.security import SecretRedactor
from gnana_autosubmitter.storage.execution_history import ExecutionHistoryStore
from gnana_autosubmitter.storage.submission_history import SubmissionHistoryStore
from gnana_autosubmitter.submission.authorized_submission_adapter import (
    AuthorizedSubmissionAdapter,
)
from gnana_autosubmitter.submission.feasibility import SubmissionFeasibilityChecker
from gnana_autosubmitter.submission.mock_judge import MockJudgeServer
from gnana_autosubmitter.submission.mock_submission_adapter import MockSubmissionAdapter
from gnana_autosubmitter.submission.submission_interface import SubmissionAdapter
from gnana_autosubmitter.testing.validation_engine import JavaTestEngine
from gnana_autosubmitter.verification.verdict_verifier import VerdictVerifier


class DailyExecutionOrchestrator:
    """Runs the 12-step daily autonomous workflow in mock mode (or gated real mode)."""

    def __init__(
        self,
        config: RuntimeConfig,
        date_manager: DateManager,
        challenge_resolver: DailyChallengeResolver,
        feasibility_checker: SubmissionFeasibilityChecker,
        problem_analyzer: ProblemAnalyzer,
        algorithm_planner: AlgorithmPlanner,
        solution_engine: JavaSolutionEngine,
        test_engine: JavaTestEngine,
        submission_adapter: SubmissionAdapter,
        verdict_verifier: VerdictVerifier,
        execution_history: ExecutionHistoryStore,
        submission_history: SubmissionHistoryStore,
        logger: ExecutionLogger | None = None,
        mock_judge: MockJudgeServer | None = None,
        execution_manager: ExecutionManager | None = None,
    ) -> None:
        self.config = config
        self.date_manager = date_manager
        self.challenge_resolver = challenge_resolver
        self.feasibility_checker = feasibility_checker
        self.problem_analyzer = problem_analyzer
        self.algorithm_planner = algorithm_planner
        self.solution_engine = solution_engine
        self.test_engine = test_engine
        self.submission_adapter = submission_adapter
        self.verdict_verifier = verdict_verifier
        self.execution_history = execution_history
        self.submission_history = submission_history
        self.logger = logger or ExecutionLogger(redactor=SecretRedactor())
        self.mock_judge = mock_judge
        self.execution_manager = execution_manager or ExecutionManager(config.execution_mode)

    def _finalize(
        self,
        *,
        run_id: str,
        today_ist: str,
        started_utc: str,
        started_ist: str,
        mode: ExecutionMode,
        feasibility_status: str,
        challenge_verified: bool,
        source: str,
        status_code: str,
        steps: list[str],
        problem_title: str = "",
        problem_number: int | None = None,
        problem_slug: str = "",
        problem_url: str = "",
        java_version: str = "",
        algorithm: str = "",
        time_complexity: str = "",
        space_complexity: str = "",
        compilation: str = "NOT_RUN",
        test_results: str = "NOT_RUN",
        repair_attempts: int = 0,
        submission_source: str = "",
        submission_id: str = "",
        verdict: str = "",
        error_detail: str = "",
        write_report_file: bool = True,
    ) -> ExecutionReport:
        completed_utc, completed_ist = self.date_manager.timestamps()
        report = ExecutionReport(
            run_id=run_id,
            date=today_ist,
            timezone=self.date_manager.timezone_name,
            started_at_utc=started_utc,
            started_at_ist=started_ist,
            completed_at_utc=completed_utc,
            completed_at_ist=completed_ist,
            execution_mode=mode.value,
            feasibility_status=feasibility_status,
            challenge_verified=challenge_verified,
            source=source,
            status_code=status_code,
            problem_title=problem_title,
            problem_number=problem_number,
            problem_slug=problem_slug,
            problem_url=problem_url,
            language="Java",
            java_version=java_version,
            algorithm=algorithm,
            time_complexity=time_complexity,
            space_complexity=space_complexity,
            compilation=compilation,
            test_results=test_results,
            repair_attempts=repair_attempts,
            submission_source=submission_source,
            submission_id=submission_id,
            verdict=verdict,
            error_detail=self.logger.redactor.redact_text(error_detail),
            steps_completed=tuple(steps),
        )
        self.execution_history.record(report)
        if write_report_file:
            self.config.reports_dir.mkdir(parents=True, exist_ok=True)
            tag = "mock" if mode == ExecutionMode.DEVELOPMENT_MOCK_MODE else "real"
            out = self.config.reports_dir / f"execution-{tag}-{today_ist}-{run_id}.json"
            out.write_text(
                json.dumps(self.logger.redactor.redact_obj(report.to_dict()), indent=2),
                encoding="utf-8",
            )
        self.logger.info(
            "run_completed",
            run_id,
            status_code=status_code,
            verdict=verdict,
            submission_source=submission_source,
            submission_id=submission_id,
        )
        return report

    def run_daily(self, write_report_file: bool = True) -> ExecutionReport:
        mode = self.execution_manager.mode
        run_id = self.execution_manager.new_run_id()
        steps: list[str] = []

        # Step 1: Resolve India calendar date & record actual start time.
        started_utc, started_ist = self.date_manager.timestamps()
        today_ist = self.date_manager.today_ist()
        steps.append("1_resolve_ist_date")
        self.logger.info("run_started", run_id, date_ist=today_ist, mode=mode.value)

        # Step 2: Verify daily challenge assignment & date.
        challenge_res = self.challenge_resolver.resolve(mode=mode, expected_date_ist=today_ist)
        steps.append("2_verify_daily_challenge")
        if not challenge_res.verified or challenge_res.challenge is None:
            feasibility = self.feasibility_checker.check()
            self.logger.warning(
                "challenge_verification_failed",
                run_id,
                reason=challenge_res.reason,
            )
            return self._finalize(
                run_id=run_id,
                today_ist=today_ist,
                started_utc=started_utc,
                started_ist=started_ist,
                mode=mode,
                feasibility_status=feasibility.status.value,
                challenge_verified=False,
                source="unverified",
                status_code=RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value,
                steps=steps,
                error_detail=challenge_res.reason,
                write_report_file=write_report_file,
            )

        challenge = challenge_res.challenge

        # Step 3: Verify submission feasibility.
        feasibility = self.feasibility_checker.check()
        steps.append("3_verify_submission_feasibility")
        if (
            mode == ExecutionMode.AUTHORIZED_REAL_MODE
            and feasibility.status != FeasibilityStatus.AUTHORIZED_SUBMISSION_AVAILABLE
        ):
            self.logger.warning(
                "real_submission_blocked_by_policy",
                run_id,
                feasibility=feasibility.status.value,
            )
            return self._finalize(
                run_id=run_id,
                today_ist=today_ist,
                started_utc=started_utc,
                started_ist=started_ist,
                mode=mode,
                feasibility_status=feasibility.status.value,
                challenge_verified=True,
                source=challenge.source,
                status_code=feasibility.status.value,
                steps=steps,
                problem_title=challenge.title,
                problem_number=challenge.problem_number,
                problem_slug=challenge.slug,
                problem_url=challenge.url,
                error_detail="; ".join(feasibility.reasons),
                write_report_file=write_report_file,
            )

        # Step 4: Analyze problem.
        analysis = self.problem_analyzer.analyze(challenge)
        steps.append("4_analyze_problem")

        # Step 5: Select optimal algorithm.
        plan = self.algorithm_planner.plan(challenge, analysis)
        steps.append("5_plan_algorithm")

        # Step 6: Generate Java solution.
        solution = self.solution_engine.generate(challenge, analysis, plan)
        steps.append("6_generate_java_solution")

        # Steps 7–9: Compile, run independent test harness (<=3 repairs), verify all pass.
        validation = self.test_engine.validate_with_repair(
            challenge=challenge,
            initial_solution=solution,
            solution_engine=self.solution_engine,
        )
        steps.append("7_compile_java")
        steps.append("8_run_tests")
        steps.append("9_verify_mandatory_tests")

        comp_status = "PASS" if validation.compilation.success else "FAIL"
        test_status = "PASS" if validation.passed else "FAIL"

        if not validation.passed:
            self.logger.error(
                "solution_validation_failed",
                run_id,
                attempts=validation.attempts_used,
                diagnostics=validation.diagnostics,
            )
            return self._finalize(
                run_id=run_id,
                today_ist=today_ist,
                started_utc=started_utc,
                started_ist=started_ist,
                mode=mode,
                feasibility_status=feasibility.status.value,
                challenge_verified=True,
                source=challenge.source,
                status_code=RunStatusCode.SOLUTION_VALIDATION_FAILED.value,
                steps=steps,
                problem_title=challenge.title,
                problem_number=challenge.problem_number,
                problem_slug=challenge.slug,
                problem_url=challenge.url,
                java_version=validation.final_solution.java_version,
                algorithm=plan.selected_algorithm,
                time_complexity=plan.time_complexity,
                space_complexity=plan.space_complexity,
                compilation=comp_status,
                test_results=test_status,
                repair_attempts=validation.attempts_used,
                error_detail=" | ".join(validation.diagnostics),
                write_report_file=write_report_file,
            )

        # Enforce mock judge awareness of current challenge when evaluating submitted code.
        if self.mock_judge is not None and isinstance(self.submission_adapter, MockSubmissionAdapter):
            self.mock_judge.register_challenge(challenge)

        # Step 10: Submit via active adapter (mock in DEVELOPMENT_MOCK_MODE).
        if isinstance(self.submission_adapter, AuthorizedSubmissionAdapter) and mode == ExecutionMode.AUTHORIZED_REAL_MODE:
            pass  # Will return fail-closed BLOCKED_UNSUPPORTED_SUBMISSION receipt.

        request = SubmissionRequest(
            execution_date=today_ist,
            problem_number=challenge.problem_number,
            problem_slug=challenge.slug,
            problem_url=challenge.url,
            language="Java",
            java_source=validation.final_solution.java_source,
            execution_mode=mode,
            problem_type=challenge.problem_type,
            run_id=run_id,
        )
        receipt = self.submission_adapter.submit(request)
        steps.append("10_submit_solution")

        if receipt.status != "SUBMITTED":
            fallback_verdict = (
                MockVerdict.MOCK_SUBMISSION_FAILED.value
                if self.submission_adapter.source == SubmissionSource.MOCK_JUDGE
                else "SUBMISSION_FAILED"
            )
            return self._finalize(
                run_id=run_id,
                today_ist=today_ist,
                started_utc=started_utc,
                started_ist=started_ist,
                mode=mode,
                feasibility_status=feasibility.status.value,
                challenge_verified=True,
                source=challenge.source,
                status_code=receipt.error_code or RunStatusCode.SUBMISSION_FAILED.value,
                steps=steps,
                problem_title=challenge.title,
                problem_number=challenge.problem_number,
                problem_slug=challenge.slug,
                problem_url=challenge.url,
                java_version=validation.final_solution.java_version,
                algorithm=plan.selected_algorithm,
                time_complexity=plan.time_complexity,
                space_complexity=plan.space_complexity,
                compilation=comp_status,
                test_results=test_status,
                repair_attempts=validation.attempts_used,
                submission_source=receipt.submission_source.value,
                submission_id=receipt.submission_id,
                verdict=fallback_verdict,
                error_detail=receipt.error_message,
                write_report_file=write_report_file,
            )

        # Step 11: Verify verdict strictly via VerdictVerifier.
        verdict = self.verdict_verifier.verify_with_polling(
            adapter=self.submission_adapter,
            submission_id=receipt.submission_id,
        )
        steps.append("11_verify_verdict")

        self.submission_history.record(
            source=verdict.submission_source,
            execution_date=today_ist,
            problem_number=challenge.problem_number,
            problem_slug=challenge.slug,
            submission_id=verdict.submission_id,
            verdict=verdict.verdict,
            java_source=validation.final_solution.java_source,
            recorded_at_utc=receipt.submitted_at_utc,
        )

        # Step 12: Record structured execution report.
        steps.append("12_record_execution_report")
        final_status = (
            RunStatusCode.COMPLETED_MOCK.value
            if mode == ExecutionMode.DEVELOPMENT_MOCK_MODE
            else RunStatusCode.COMPLETED_REAL.value
        )
        return self._finalize(
            run_id=run_id,
            today_ist=today_ist,
            started_utc=started_utc,
            started_ist=started_ist,
            mode=mode,
            feasibility_status=feasibility.status.value,
            challenge_verified=True,
            source=challenge.source,
            status_code=final_status,
            steps=steps,
            problem_title=challenge.title,
            problem_number=challenge.problem_number,
            problem_slug=challenge.slug,
            problem_url=challenge.url,
            java_version=validation.final_solution.java_version,
            algorithm=plan.selected_algorithm,
            time_complexity=plan.time_complexity,
            space_complexity=plan.space_complexity,
            compilation=comp_status,
            test_results=test_status,
            repair_attempts=validation.attempts_used,
            submission_source=verdict.submission_source.value,
            submission_id=verdict.submission_id,
            verdict=verdict.verdict,
            error_detail="" if verdict.verified else verdict.detail,
            write_report_file=write_report_file,
        )


def build_default_orchestrator(
    config: RuntimeConfig,
    fixture_file: str | None = None,
) -> DailyExecutionOrchestrator:
    """Wire together default components without ever touching real LeetCode."""
    redactor = SecretRedactor()
    date_manager = DateManager()
    exec_history = ExecutionHistoryStore(config.state_dir, redactor=redactor)
    sub_history = SubmissionHistoryStore(config.state_dir)
    logger = ExecutionLogger(
        log_path=config.state_dir / "logs" / "audit.jsonl",
        redactor=redactor,
    )
    feasibility = SubmissionFeasibilityChecker()
    test_engine = JavaTestEngine(
        compile_timeout_sec=config.compile_timeout_sec,
        test_timeout_sec=config.test_timeout_sec,
        max_repair_attempts=config.max_repair_attempts,
    )

    if config.execution_mode == ExecutionMode.AUTHORIZED_REAL_MODE:
        from gnana_autosubmitter.challenge.daily_challenge_resolver import (
            VerifiedOfficialChallengeProvider,
        )

        provider = VerifiedOfficialChallengeProvider()
        adapter: SubmissionAdapter = AuthorizedSubmissionAdapter(
            feasibility_checker=feasibility,
            secure_auth_configured=False,
            user_explicitly_approved=config.real_submission_user_approved,
            safeguards_verified=config.real_submission_safeguards_passed,
        )
        mock_judge = None
    else:
        from gnana_autosubmitter.challenge.daily_challenge_resolver import (
            FixtureChallengeProvider,
        )
        from gnana_autosubmitter.submission.mock_auth import MockAuthService

        provider = FixtureChallengeProvider(
            fixture_dir=config.fixture_dir,
            fixture_file=fixture_file,
            bind_date_to_request=True,
        )
        mock_judge = MockJudgeServer(test_engine=test_engine)
        auth_service = MockAuthService(redactor=redactor)
        adapter = MockSubmissionAdapter(
            auth_service=auth_service,
            judge_server=mock_judge,
            submission_history=sub_history,
            current_date_ist_provider=date_manager.today_ist,
        )

    return DailyExecutionOrchestrator(
        config=config,
        date_manager=date_manager,
        challenge_resolver=DailyChallengeResolver(date_manager, provider),
        feasibility_checker=feasibility,
        problem_analyzer=ProblemAnalyzer(),
        algorithm_planner=AlgorithmPlanner(),
        solution_engine=JavaSolutionEngine(),
        test_engine=test_engine,
        submission_adapter=adapter,
        verdict_verifier=VerdictVerifier(),
        execution_history=exec_history,
        submission_history=sub_history,
        logger=logger,
        mock_judge=mock_judge,
    )
