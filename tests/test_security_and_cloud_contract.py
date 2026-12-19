"""Simulated tests for Scenarios 15-16, isolation invariants, and CLI smoke tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from gnana_autosubmitter.agent.execution_manager import ExecutionManager
from gnana_autosubmitter.config import (
    ExecutionMode,
    ModeTransitionError,
    SecurityInvariantError,
    SubmissionSource,
)
from gnana_autosubmitter.models import ExecutionReport
from gnana_autosubmitter.monitoring.execution_logger import ExecutionLogger
from gnana_autosubmitter.monitoring.security import (
    REDACTED_VALUE,
    MaskedSecret,
    SecretManager,
    SecretRedactor,
)
from gnana_autosubmitter.storage.execution_history import ExecutionHistoryStore
from gnana_autosubmitter.storage.submission_history import SubmissionHistoryStore
from gnana_autosubmitter.submission.feasibility import SubmissionFeasibilityChecker


REPO_ROOT = Path(__file__).resolve().parent.parent


def test_scenario_15_secret_masking_and_policy_blocks(tmp_path: Path, monkeypatch) -> None:
    redactor = SecretRedactor()
    fake_tok = "gho_1234567890abcdefghijklmnop"
    secret = MaskedSecret("test_token", fake_tok)
    redactor.register(secret)

    assert str(secret) == REDACTED_VALUE
    assert fake_tok not in repr(secret)

    log_path = tmp_path / "audit.jsonl"
    logger = ExecutionLogger(log_path=log_path, redactor=redactor)
    logger.info(
        "secret_test",
        "run-test",
        message=f"Bearer {fake_tok} LEETCODE_SESSION=abc12345 csrftoken=xyz98765",
        password="fake_value_should_redact",
        api_key="AIzaSyDummyKeyValueForRedactionTest12345",
    )
    raw_log = log_path.read_text(encoding="utf-8")
    assert fake_tok not in raw_log
    assert "abc12345" not in raw_log
    assert "xyz98765" not in raw_log
    assert "fake_value_should_redact" not in raw_log
    assert "AIzaSyDummyKeyValueForRedactionTest12345" not in raw_log
    assert REDACTED_VALUE in raw_log

    # Forbidden env vars must be refused by policy.
    mgr = SecretManager(redactor=redactor)
    for forbidden in ("LEETCODE_PASSWORD", "LEETCODE_SESSION", "CSRFTOKEN"):
        with pytest.raises(PermissionError):
            mgr.get_secret(forbidden)

    # Prompt sanitizer removes secrets before any AI model call.
    monkeypatch.setenv("ALLOWED_TEST_VAR", "MOCK_ONLY_DO_NOT_USE_REAL_supersecretval")
    mgr_allow = SecretManager(redactor=redactor, allowed_keys=frozenset({"ALLOWED_TEST_VAR"}))
    loaded = mgr_allow.get_secret("ALLOWED_TEST_VAR")
    assert loaded is not None
    assert "supersecretval" not in mgr_allow.sanitize_prompt_payload(
        "Solve problem with MOCK_ONLY_DO_NOT_USE_REAL_supersecretval"
    )


def test_scenario_16_cloud_automation_contract_simulated_only() -> None:
    """Validates cloud automation contract files only.

    NOTE: This is a SIMULATED static contract check. It does NOT claim that a real
    laptop-disconnected execution on Google-managed Remote Agents was verified.
    """
    spec_path = REPO_ROOT / "automation" / "cloud_automation_spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    assert spec["execution_surface"] == "ANTIGRAVITY_REMOTE_AGENT_CLOUD"
    assert spec["laptop_dependency"] is False
    assert spec["schedule"]["cron"] == "CRON_TZ=Asia/Kolkata 0 7 * * *"
    assert spec["default_execution_mode"] == ExecutionMode.DEVELOPMENT_MOCK_MODE.value
    assert spec["policy_gate"] == "BLOCKED_UNSUPPORTED_SUBMISSION"
    assert spec["repository"] == "GNANA-TIRUPATI/gnana-daily-leetcode-autopilot"
    assert spec["status"] == "NOT_PROVISIONED_REQUIRES_CLOUD_UI"

    # Confirm GitHub Actions workflow has no conflicting daily cron schedule.
    ci_yaml = (REPO_ROOT / ".github" / "workflows" / "daily.yml").read_text(encoding="utf-8")
    assert "\n  schedule:" not in ci_yaml
    assert "0 20 * * *" not in ci_yaml

    # Confirm interim GitHub Actions mock workflow runs strictly in mock mode at 7 AM IST.
    mock_wf = (
        REPO_ROOT / ".github" / "workflows" / "daily-mock-autosubmitter.yml"
    ).read_text(encoding="utf-8")
    assert 'cron: "0 7 * * *"' in mock_wf
    assert 'timezone: "Asia/Kolkata"' in mock_wf
    assert "--mode DEVELOPMENT_MOCK_MODE" in mock_wf
    assert "AUTHORIZED_REAL_MODE" not in mock_wf
    assert "secrets." not in mock_wf

    # Confirm Remote Agent environment.json and AGENTS.md exist.
    assert (REPO_ROOT / ".agents" / "environment.json").exists()
    assert (REPO_ROOT / "AGENTS.md").exists()


def test_history_store_strict_mock_real_isolation(tmp_path: Path) -> None:
    eh = ExecutionHistoryStore(tmp_path)
    sh = SubmissionHistoryStore(tmp_path)

    bad_mock_report = ExecutionReport(
        run_id="r1",
        date="2026-12-19",
        timezone="Asia/Kolkata",
        started_at_utc="2026-12-19T01:30:00+00:00",
        started_at_ist="2026-12-19T07:00:00+05:30",
        completed_at_utc="2026-12-19T01:30:05+00:00",
        completed_at_ist="2026-12-19T07:00:05+05:30",
        execution_mode=ExecutionMode.DEVELOPMENT_MOCK_MODE.value,
        feasibility_status="BLOCKED_UNSUPPORTED_SUBMISSION",
        challenge_verified=True,
        source="mock_fixture",
        status_code="COMPLETED_MOCK",
        submission_source=SubmissionSource.MOCK_JUDGE.value,
        submission_id="MOCK-000001",
        verdict="ACCEPTED",  # Forbidden unprefixed verdict in mock mode!
    )
    with pytest.raises(SecurityInvariantError):
        eh.record(bad_mock_report)

    with pytest.raises(SecurityInvariantError):
        sh.record(
            source=SubmissionSource.REAL_LEETCODE,
            execution_date="2026-12-19",
            problem_number=1,
            problem_slug="two-sum",
            submission_id="MOCK-000001",
            verdict="ACCEPTED",
            java_source="class Solution {}",
            recorded_at_utc="2026-12-19T01:30:00+00:00",
        )


def test_mode_transition_never_switches_silently() -> None:
    em = ExecutionManager(ExecutionMode.DEVELOPMENT_MOCK_MODE)
    feasibility = SubmissionFeasibilityChecker().check()
    with pytest.raises(ModeTransitionError):
        em.request_mode_transition(
            target_mode=ExecutionMode.AUTHORIZED_REAL_MODE,
            feasibility=feasibility,
            explicit_user_approval=True,
            secure_auth_configured=True,
            safeguards_passed=True,
        )
    assert em.mode == ExecutionMode.DEVELOPMENT_MOCK_MODE


def test_cli_feasibility_and_mock_run(tmp_path: Path) -> None:
    f_proc = subprocess.run(
        [sys.executable, "-m", "gnana_autosubmitter", "feasibility"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    f_data = json.loads(f_proc.stdout)
    assert f_data["status"] == "BLOCKED_UNSUPPORTED_SUBMISSION"

    r_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "gnana_autosubmitter",
            "run",
            "--mode",
            "DEVELOPMENT_MOCK_MODE",
            "--state-dir",
            str(tmp_path / "state"),
            "--output-dir",
            str(tmp_path / "reports"),
            "--fixture-file",
            "0001_two_sum.json",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    r_data = json.loads(r_proc.stdout)
    assert r_data["execution_mode"] == "DEVELOPMENT_MOCK_MODE"
    assert r_data["submission_source"] == "MOCK_JUDGE"
    assert r_data["submission_id"].startswith("MOCK-")
    assert r_data["verdict"] == "MOCK_ACCEPTED"
    assert r_data["compilation"] == "PASS"
    assert r_data["test_results"] == "PASS"
    assert len(r_data["steps_completed"]) == 12
