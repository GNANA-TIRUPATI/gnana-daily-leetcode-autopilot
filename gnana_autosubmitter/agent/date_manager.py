"""Asia/Kolkata calendar date and timestamp manager."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from typing import Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from gnana_autosubmitter.config import (
    INDIA_TIMEZONE_NAME,
    INDIA_UTC_OFFSET_HOURS,
    INDIA_UTC_OFFSET_MINUTES,
)


def get_india_timezone() -> tzinfo:
    """Return Asia/Kolkata ZoneInfo, falling back to fixed UTC+05:30 if tzdata absent.

    India does not observe Daylight Saving Time, so UTC+05:30 is exact.
    """
    try:
        return ZoneInfo(INDIA_TIMEZONE_NAME)
    except ZoneInfoNotFoundError:
        return timezone(
            timedelta(hours=INDIA_UTC_OFFSET_HOURS, minutes=INDIA_UTC_OFFSET_MINUTES),
            name=INDIA_TIMEZONE_NAME,
        )


class DateManager:
    """Resolves current India calendar dates and paired UTC/IST timestamps."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._tz = get_india_timezone()
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    @property
    def timezone_name(self) -> str:
        return INDIA_TIMEZONE_NAME

    def now_utc(self) -> datetime:
        current = self._clock()
        if current.tzinfo is None:
            return current.replace(tzinfo=timezone.utc)
        return current.astimezone(timezone.utc)

    def now_ist(self) -> datetime:
        return self.now_utc().astimezone(self._tz)

    def today_ist(self) -> str:
        """Return current India calendar date as YYYY-MM-DD."""
        return self.now_ist().strftime("%Y-%m-%d")

    def timestamps(self) -> tuple[str, str]:
        """Return (utc_iso, ist_iso) timestamp pair."""
        utc_dt = self.now_utc()
        ist_dt = utc_dt.astimezone(self._tz)
        return (utc_dt.isoformat(), ist_dt.isoformat())

    @staticmethod
    def is_valid_iso_date(date_str: str) -> bool:
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            return len(date_str) == 10
        except (TypeError, ValueError):
            return False
