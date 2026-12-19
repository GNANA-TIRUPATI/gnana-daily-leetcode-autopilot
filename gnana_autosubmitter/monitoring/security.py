"""Security controls: secret masking, redaction, and rate limiting."""

from __future__ import annotations

import os
import re
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable


REDACTED_VALUE = "***REDACTED***"


class MaskedSecret:
    """Wrapper ensuring secret values never leak into str(), repr(), or logs."""

    __slots__ = ("_value", "name")

    def __init__(self, name: str, value: str) -> None:
        self.name = name
        self._value = value

    def reveal_for_authorized_sink(self) -> str:
        """Explicitly unwrap secret strictly at an authorized boundary."""
        return self._value

    def __str__(self) -> str:
        return REDACTED_VALUE

    def __repr__(self) -> str:
        return f"MaskedSecret(name={self.name!r}, value={REDACTED_VALUE!r})"

    def __bool__(self) -> bool:
        return bool(self._value)


_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    # GitHub tokens
    re.compile(r"\b(?:gho|ghp|ghu|ghs|ghr)_[A-Za-z0-9_]{10,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"),
    # Generic bearer / basic / token headers
    re.compile(r"(?i)(authorization\s*[:=]\s*(?:bearer|basic)\s+)[^\s\"',;]+"),
    # LeetCode cookies (defensive masking if ever accidentally encountered)
    re.compile(r"(?i)((?:LEETCODE_SESSION|csrftoken)\s*[:=]\s*)[^\s\"';,]+"),
    # Key/value secret assignments
    re.compile(
        r"(?i)((?:password|passwd|secret|api_key|apikey|access_token|session_token|token)\s*[:=]\s*['\"]?)([^'\"\s,;}{]+)"
    ),
    # Runtime mock passwords
    re.compile(r"\bMOCK_ONLY_DO_NOT_USE_REAL_[A-Za-z0-9_\-]{8,}\b"),
    # Mock session tokens
    re.compile(r"\bMOCK_SESS_[A-Za-z0-9_\-]{8,}\b"),
    # Google API keys
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
)


class SecretRedactor:
    """Scrubs known secret values and secret-like patterns from text and dicts."""

    def __init__(self) -> None:
        self._literal_secrets: set[str] = set()

    def register(self, secret: MaskedSecret | str) -> None:
        raw = secret.reveal_for_authorized_sink() if isinstance(secret, MaskedSecret) else secret
        if raw and len(raw) >= 4:
            self._literal_secrets.add(raw)

    def redact_text(self, text: str) -> str:
        if not text:
            return text
        sanitized = text
        for literal in sorted(self._literal_secrets, key=len, reverse=True):
            if literal in sanitized:
                sanitized = sanitized.replace(literal, REDACTED_VALUE)
        for pattern in _SECRET_PATTERNS:
            if pattern.groups == 0:
                sanitized = pattern.sub(REDACTED_VALUE, sanitized)
            elif pattern.groups == 1:
                sanitized = pattern.sub(rf"\1{REDACTED_VALUE}", sanitized)
            else:
                sanitized = pattern.sub(rf"\1{REDACTED_VALUE}", sanitized)
        return sanitized

    def redact_obj(self, obj: Any) -> Any:
        if isinstance(obj, MaskedSecret):
            return REDACTED_VALUE
        if isinstance(obj, str):
            return self.redact_text(obj)
        if isinstance(obj, dict):
            redacted: dict[Any, Any] = {}
            for k, v in obj.items():
                key_str = str(k).lower()
                if any(
                    tok in key_str
                    for tok in (
                        "password",
                        "passwd",
                        "secret",
                        "cookie",
                        "csrftoken",
                        "leetcode_session",
                        "access_token",
                        "session_token",
                        "authorization",
                        "api_key",
                    )
                ):
                    redacted[k] = REDACTED_VALUE
                else:
                    redacted[k] = self.redact_obj(v)
            return redacted
        if isinstance(obj, list):
            return [self.redact_obj(item) for item in obj]
        if isinstance(obj, tuple):
            return tuple(self.redact_obj(item) for item in obj)
        return obj


class SecretManager:
    """Least-privilege environment-variable secret loader with redaction."""

    _FORBIDDEN_ENV_KEYS = frozenset(
        {"LEETCODE_PASSWORD", "LEETCODE_SESSION", "LEETCODE_CSRFTOKEN", "CSRFTOKEN"}
    )

    def __init__(
        self,
        redactor: SecretRedactor | None = None,
        allowed_keys: frozenset[str] | None = None,
    ) -> None:
        self.redactor = redactor or SecretRedactor()
        self.allowed_keys = allowed_keys or frozenset()

    def get_secret(self, env_key: str) -> MaskedSecret | None:
        if env_key.upper() in self._FORBIDDEN_ENV_KEYS:
            raise PermissionError(
                f"Access to forbidden credential variable {env_key!r} is blocked by policy."
            )
        if self.allowed_keys and env_key not in self.allowed_keys:
            raise PermissionError(
                f"Environment key {env_key!r} is not in the least-privilege allowlist."
            )
        value = os.environ.get(env_key)
        if value is None or value == "":
            return None
        masked = MaskedSecret(env_key, value)
        self.redactor.register(masked)
        return masked

    def sanitize_prompt_payload(self, prompt_text: str) -> str:
        """Guarantee no registered secrets or credential patterns reach AI models."""
        return self.redactor.redact_text(prompt_text)


@dataclass
class RateLimiter:
    """Protects submission boundaries against bursts and daily over-submission."""

    max_per_day: int = 3
    min_cooldown_sec: float = 2.0
    clock: Callable[[], float] = time.monotonic
    _timestamps: deque[float] = field(default_factory=deque)
    _daily_counts: dict[str, int] = field(default_factory=dict)

    def check_and_record(self, date_ist: str) -> tuple[bool, str]:
        now = self.clock()
        day_count = self._daily_counts.get(date_ist, 0)
        if day_count >= self.max_per_day:
            return (
                False,
                f"Daily submission cap reached ({day_count}/{self.max_per_day}) for {date_ist}",
            )
        if self._timestamps and (now - self._timestamps[-1]) < self.min_cooldown_sec:
            remaining = self.min_cooldown_sec - (now - self._timestamps[-1])
            return (
                False,
                f"Rate limit cooldown active ({remaining:.2f}s remaining)",
            )
        self._timestamps.append(now)
        self._daily_counts[date_ist] = day_count + 1
        return (True, "OK")
