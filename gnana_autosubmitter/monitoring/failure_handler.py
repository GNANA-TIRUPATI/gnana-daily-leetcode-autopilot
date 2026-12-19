"""Safe failure classification and bounded retry helper."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, TypeVar

from gnana_autosubmitter.monitoring.security import SecretRedactor


T = TypeVar("T")


class TransientNetworkError(RuntimeError):
    """Error eligible for bounded retry with exponential backoff."""


class NonRetryableError(RuntimeError):
    """Error that must halt immediately without retrying."""


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_sec: float = 0.05
    backoff_multiplier: float = 2.0
    max_delay_sec: float = 1.0


class FailureHandler:
    """Classifies exceptions, redacts messages, and performs safe retries."""

    def __init__(
        self,
        redactor: SecretRedactor | None = None,
        retry_policy: RetryPolicy | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.redactor = redactor or SecretRedactor()
        self.retry_policy = retry_policy or RetryPolicy()
        self.sleep_fn = sleep_fn

    def sanitize_error(self, exc: BaseException) -> str:
        return self.redactor.redact_text(f"{type(exc).__name__}: {exc}")

    def run_with_retry(
        self,
        operation: Callable[[], T],
        operation_name: str,
        retryable_types: tuple[type[BaseException], ...] = (TransientNetworkError,),
    ) -> T:
        policy = self.retry_policy
        delay = policy.base_delay_sec
        last_exc: BaseException | None = None
        for attempt in range(1, policy.max_attempts + 1):
            try:
                return operation()
            except retryable_types as exc:
                last_exc = exc
                if attempt >= policy.max_attempts:
                    break
                self.sleep_fn(min(delay, policy.max_delay_sec))
                delay *= policy.backoff_multiplier
        assert last_exc is not None
        raise TransientNetworkError(
            f"{operation_name} failed after {policy.max_attempts} attempt(s): "
            f"{self.sanitize_error(last_exc)}"
        ) from last_exc
