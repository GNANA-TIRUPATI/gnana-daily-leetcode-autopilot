"""Simulated tests for Scenarios 4-7: Java compilation, testing, and 3-attempt repair."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gnana_autosubmitter.config import RunStatusCode
from gnana_autosubmitter.challenge.daily_challenge_resolver import load_challenge_from_dict
from gnana_autosubmitter.intelligence.algorithm_planner import AlgorithmPlanner
from gnana_autosubmitter.intelligence.java_solution_engine import (
    DeterministicReferenceBackend,
    JavaSolutionEngine,
    SolutionGeneratorBackend,
)
from gnana_autosubmitter.intelligence.problem_analyzer import ProblemAnalyzer
from gnana_autosubmitter.models import AlgorithmPlan, ChallengeRecord, ProblemAnalysis
from gnana_autosubmitter.monitoring.security import SecretRedactor
from gnana_autosubmitter.testing.validation_engine import JavaTestEngine


FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "mock_challenges"


def _load_fixture(name: str):
    raw = json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))
    return load_challenge_from_dict(raw)


class _FaultyThenRepairedBackend(SolutionGeneratorBackend):
    """Emits broken code on first N attempts, then delegates to reference backend."""

    def __init__(self, initial_source: str, fail_repairs: int = 0) -> None:
        self.initial_source = initial_source
        self.fail_repairs = fail_repairs
        self.repair_calls = 0
        self._ref = DeterministicReferenceBackend()

    def generate(
        self,
        challenge: ChallengeRecord,
        analysis: ProblemAnalysis,
        plan: AlgorithmPlan,
        redactor: SecretRedactor,
    ) -> tuple[str, tuple[str, ...]]:
        return (self.initial_source, ("injected faulty initial solution",))

    def repair(
        self,
        challenge: ChallengeRecord,
        current_source: str,
        diagnosis: str,
        attempt: int,
        redactor: SecretRedactor,
    ) -> tuple[str, tuple[str, ...]]:
        self.repair_calls += 1
        if self.repair_calls <= self.fail_repairs:
            return (self.initial_source, (f"still broken attempt {attempt}",))
        return self._ref.repair(challenge, current_source, diagnosis, attempt, redactor)


@pytest.mark.parametrize(
    "fixture_name",
    [
        "0001_two_sum.json",
        "0020_valid_parentheses.json",
        "0053_maximum_subarray.json",
        "0704_binary_search.json",
        "0121_buy_sell_stock.json",
        "0560_subarray_sum_equals_k.json",
    ],
)
def test_scenarios_04_and_06_all_fixtures_compile_and_pass_samples_and_edges(
    fixture_name: str,
) -> None:
    challenge = _load_fixture(fixture_name)
    analysis = ProblemAnalyzer().analyze(challenge)
    assert not analysis.missing_fields
    plan = AlgorithmPlanner().plan(challenge, analysis)
    engine = JavaSolutionEngine()
    solution = engine.generate(challenge, analysis, plan)
    validation = JavaTestEngine().validate_with_repair(challenge, solution, engine)

    assert validation.compilation.success is True
    assert validation.passed is True
    assert validation.status_code == "PASS"
    assert validation.attempts_used == 0
    assert len(validation.test_results) > len(challenge.examples)
    assert all(r.passed for r in validation.test_results)


def test_scenario_05_compilation_failure_diagnosed_and_repaired() -> None:
    challenge = _load_fixture("0704_binary_search.json")
    analysis = ProblemAnalyzer().analyze(challenge)
    plan = AlgorithmPlanner().plan(challenge, analysis)

    backend = _FaultyThenRepairedBackend(
        initial_source="class Solution { public int search(int[] nums, int target) { return BROKEN }",
        fail_repairs=0,
    )
    engine = JavaSolutionEngine(backend=backend)
    initial = engine.generate(challenge, analysis, plan)
    validation = JavaTestEngine().validate_with_repair(challenge, initial, engine)

    assert backend.repair_calls == 1
    assert validation.passed is True
    assert validation.attempts_used == 1
    assert any("COMPILATION_ERROR" in d for d in validation.diagnostics)


def test_scenario_05_unrepairable_compilation_failure_stops_after_3_repairs() -> None:
    challenge = _load_fixture("0704_binary_search.json")
    analysis = ProblemAnalyzer().analyze(challenge)
    plan = AlgorithmPlanner().plan(challenge, analysis)

    backend = _FaultyThenRepairedBackend(
        initial_source="class Solution { syntax error !!! }",
        fail_repairs=10,
    )
    engine = JavaSolutionEngine(backend=backend)
    initial = engine.generate(challenge, analysis, plan)
    validation = JavaTestEngine(max_repair_attempts=3).validate_with_repair(
        challenge, initial, engine
    )

    assert backend.repair_calls == 3
    assert validation.compilation.success is False
    assert validation.passed is False
    assert validation.status_code == RunStatusCode.SOLUTION_VALIDATION_FAILED.value


def test_scenario_07_incorrect_java_answer_repaired_and_unrepairable_rejected() -> None:
    challenge = _load_fixture("0053_maximum_subarray.json")
    analysis = ProblemAnalyzer().analyze(challenge)
    plan = AlgorithmPlanner().plan(challenge, analysis)

    # Compiles cleanly but returns wrong answer (always 0).
    wrong_code = "class Solution { public int maxSubArray(int[] nums) { return 0; } }"

    repaired_backend = _FaultyThenRepairedBackend(initial_source=wrong_code, fail_repairs=1)
    repaired_engine = JavaSolutionEngine(backend=repaired_backend)
    res_fixed = JavaTestEngine().validate_with_repair(
        challenge,
        repaired_engine.generate(challenge, analysis, plan),
        repaired_engine,
    )
    assert res_fixed.passed is True
    assert repaired_backend.repair_calls == 2

    broken_backend = _FaultyThenRepairedBackend(initial_source=wrong_code, fail_repairs=5)
    broken_engine = JavaSolutionEngine(backend=broken_backend)
    res_failed = JavaTestEngine(max_repair_attempts=3).validate_with_repair(
        challenge,
        broken_engine.generate(challenge, analysis, plan),
        broken_engine,
    )
    assert res_failed.compilation.success is True  # Compilation alone is NOT proof of correctness!
    assert res_failed.passed is False
    assert res_failed.status_code == RunStatusCode.SOLUTION_VALIDATION_FAILED.value
    assert broken_backend.repair_calls == 3
