"""Simulated tests for Scenarios 1-3: challenge date resolution and provenance."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from gnana_autosubmitter.agent.date_manager import DateManager
from gnana_autosubmitter.challenge.daily_challenge_resolver import (
    ChallengeSourceUnavailableError,
    DailyChallengeResolver,
    FixtureChallengeProvider,
    StaticChallengeProvider,
    VerifiedOfficialChallengeProvider,
    load_challenge_from_dict,
)
from gnana_autosubmitter.config import ExecutionMode, RunStatusCode
import json


FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "mock_challenges"


def _load_two_sum_for_date(date_ist: str, source: str = "mock_fixture", verified: bool = True):
    raw = json.loads((FIXTURE_DIR / "0001_two_sum.json").read_text(encoding="utf-8"))
    raw["source"] = source
    raw["source_verified"] = verified
    return load_challenge_from_dict(raw, override_date=date_ist)


def test_ist_date_rollover_from_utc() -> None:
    # 2026-12-18 19:00 UTC == 2026-12-19 00:30 IST (+05:30)
    dm = DateManager(clock=lambda: datetime(2026, 12, 18, 19, 0, tzinfo=timezone.utc))
    assert dm.timezone_name == "Asia/Kolkata"
    assert dm.today_ist() == "2026-12-19"
    utc_iso, ist_iso = dm.timestamps()
    assert utc_iso.startswith("2026-12-18T19:00:00")
    assert ist_iso.startswith("2026-12-19T00:30:00+05:30")


def test_scenario_01_correct_daily_challenge_date_simulated() -> None:
    dm = DateManager(clock=lambda: datetime(2026, 12, 19, 1, 30, tzinfo=timezone.utc))  # 07:00 IST
    challenge = _load_two_sum_for_date("2026-12-19")
    resolver = DailyChallengeResolver(dm, StaticChallengeProvider(challenge=challenge))
    res = resolver.resolve(mode=ExecutionMode.DEVELOPMENT_MOCK_MODE)
    assert res.verified is True
    assert res.expected_date_ist == "2026-12-19"
    assert res.challenge is not None
    assert res.challenge.problem_number == 1
    assert res.challenge.slug == "two-sum"


def test_scenario_02_rejects_yesterday_challenge_simulated() -> None:
    dm = DateManager(clock=lambda: datetime(2026, 12, 19, 1, 30, tzinfo=timezone.utc))
    stale = _load_two_sum_for_date("2026-12-18")
    resolver = DailyChallengeResolver(dm, StaticChallengeProvider(challenge=stale))
    res = resolver.resolve(mode=ExecutionMode.DEVELOPMENT_MOCK_MODE)
    assert res.verified is False
    assert res.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value
    assert "Stale challenge rejected" in res.reason


def test_scenario_02_rejects_future_challenge_simulated() -> None:
    dm = DateManager(clock=lambda: datetime(2026, 12, 19, 1, 30, tzinfo=timezone.utc))
    future = _load_two_sum_for_date("2026-12-20")
    resolver = DailyChallengeResolver(dm, StaticChallengeProvider(challenge=future))
    res = resolver.resolve(mode=ExecutionMode.DEVELOPMENT_MOCK_MODE)
    assert res.verified is False
    assert res.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value
    assert "Future challenge rejected" in res.reason


def test_scenario_02_rejects_unverified_and_mock_fixture_in_real_mode() -> None:
    dm = DateManager(clock=lambda: datetime(2026, 12, 19, 1, 30, tzinfo=timezone.utc))
    unverified = _load_two_sum_for_date("2026-12-19", verified=False)
    res = DailyChallengeResolver(dm, StaticChallengeProvider(challenge=unverified)).resolve(
        mode=ExecutionMode.DEVELOPMENT_MOCK_MODE
    )
    assert res.verified is False
    assert res.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value

    mock_fix = _load_two_sum_for_date("2026-12-19")
    res_real = DailyChallengeResolver(dm, StaticChallengeProvider(challenge=mock_fix)).resolve(
        mode=ExecutionMode.AUTHORIZED_REAL_MODE
    )
    assert res_real.verified is False
    assert res_real.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value


def test_scenario_03_challenge_source_unavailable_simulated() -> None:
    dm = DateManager(clock=lambda: datetime(2026, 12, 19, 1, 30, tzinfo=timezone.utc))
    resolver = DailyChallengeResolver(
        dm,
        StaticChallengeProvider(error=ChallengeSourceUnavailableError("simulated outage")),
    )
    res = resolver.resolve(mode=ExecutionMode.DEVELOPMENT_MOCK_MODE)
    assert res.verified is False
    assert res.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value
    assert "simulated outage" in res.reason

    # Official provider MUST remain fail-closed without scraping.
    res_official = DailyChallengeResolver(dm, VerifiedOfficialChallengeProvider()).resolve(
        mode=ExecutionMode.AUTHORIZED_REAL_MODE
    )
    assert res_official.verified is False
    assert res_official.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value
    assert "NO_OFFICIALLY_PERMITTED_SOURCE" in res_official.reason


def test_fixture_provider_respects_unbound_date_check() -> None:
    provider = FixtureChallengeProvider(
        fixture_dir=FIXTURE_DIR,
        fixture_file="0001_two_sum.json",
        bind_date_to_request=False,
    )
    dm = DateManager(clock=lambda: datetime(2026, 12, 25, 1, 30, tzinfo=timezone.utc))
    res = DailyChallengeResolver(dm, provider).resolve(mode=ExecutionMode.DEVELOPMENT_MOCK_MODE)
    assert res.verified is False
    assert res.status_code == RunStatusCode.CHALLENGE_VERIFICATION_FAILED.value
