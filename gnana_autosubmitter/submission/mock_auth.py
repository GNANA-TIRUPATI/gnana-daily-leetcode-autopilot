"""Simulated authentication service using fake runtime-generated test values."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass
from typing import Callable

from gnana_autosubmitter.monitoring.security import MaskedSecret, SecretRedactor


class MockAuthenticationError(RuntimeError):
    """Raised when simulated mock authentication fails."""


class MockSessionExpiredError(RuntimeError):
    """Raised when a simulated mock session token has expired."""


@dataclass(frozen=True)
class MockCredentials:
    """Fake non-real credentials that can never authenticate with LeetCode."""

    username: str
    password: MaskedSecret
    environment_tag: str = "MOCK_SANDBOX_ONLY"

    def __post_init__(self) -> None:
        raw = self.password.reveal_for_authorized_sink()
        if not raw.startswith("MOCK_ONLY_DO_NOT_USE_REAL_"):
            raise ValueError(
                "MockCredentials only accepts fake values prefixed with 'MOCK_ONLY_DO_NOT_USE_REAL_'."
            )


def generate_dummy_credentials(redactor: SecretRedactor | None = None) -> MockCredentials:
    """Generate ephemeral dummy credentials at runtime (no static secrets in source)."""
    dummy_password = MaskedSecret(
        "mock_password",
        f"MOCK_ONLY_DO_NOT_USE_REAL_{secrets.token_urlsafe(16)}",
    )
    if redactor is not None:
        redactor.register(dummy_password)
    return MockCredentials(
        username="mock_user_gnana_sandbox",
        password=dummy_password,
    )


@dataclass(frozen=True)
class MockSession:
    username: str
    token: MaskedSecret
    issued_at: float
    expires_at: float
    source: str = "MOCK_AUTH"

    def is_expired(self, now: float) -> bool:
        return now >= self.expires_at


class MockAuthService:
    """Simulates login, auth failure, and session expiry without contacting LeetCode."""

    def __init__(
        self,
        redactor: SecretRedactor | None = None,
        session_ttl_sec: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
        force_auth_failure: bool = False,
    ) -> None:
        self.redactor = redactor or SecretRedactor()
        self.session_ttl_sec = session_ttl_sec
        self.clock = clock
        self.force_auth_failure = force_auth_failure
        self._registered = generate_dummy_credentials(self.redactor)
        self._sessions: dict[str, MockSession] = {}

    @property
    def default_dummy_credentials(self) -> MockCredentials:
        return self._registered

    def authenticate(self, credentials: MockCredentials) -> MockSession:
        if self.force_auth_failure:
            raise MockAuthenticationError("Simulated mock authentication failure (forced).")
        if credentials.username != self._registered.username:
            raise MockAuthenticationError("Simulated mock authentication failure: unknown mock user.")
        supplied = credentials.password.reveal_for_authorized_sink()
        expected = self._registered.password.reveal_for_authorized_sink()
        if not secrets.compare_digest(supplied, expected):
            raise MockAuthenticationError("Simulated mock authentication failure: invalid dummy credential.")
        now = self.clock()
        token_value = f"MOCK_SESS_{secrets.token_urlsafe(16)}"
        token = MaskedSecret("mock_session_token", token_value)
        self.redactor.register(token)
        session = MockSession(
            username=credentials.username,
            token=token,
            issued_at=now,
            expires_at=now + self.session_ttl_sec,
        )
        self._sessions[token_value] = session
        return session

    def validate_session(self, session: MockSession | None) -> None:
        if session is None:
            raise MockSessionExpiredError("No active mock session.")
        token_value = session.token.reveal_for_authorized_sink()
        stored = self._sessions.get(token_value)
        if stored is None:
            raise MockSessionExpiredError("Mock session token is unrecognized.")
        if stored.is_expired(self.clock()):
            raise MockSessionExpiredError("Simulated mock session expired.")
