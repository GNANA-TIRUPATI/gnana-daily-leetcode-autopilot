"""Structured JSONL execution audit logger with automatic secret redaction."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from gnana_autosubmitter.monitoring.security import SecretRedactor


class ExecutionLogger:
    """Appends redacted structured audit events to a JSONL log file."""

    def __init__(
        self,
        log_path: Path | None = None,
        redactor: SecretRedactor | None = None,
    ) -> None:
        self.log_path = log_path
        self.redactor = redactor or SecretRedactor()
        self.events: list[dict[str, Any]] = []

    def log(
        self,
        level: str,
        event: str,
        run_id: str,
        **fields: Any,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "level": level.upper(),
            "event": event,
            "run_id": run_id,
            "fields": self.redactor.redact_obj(fields),
        }
        self.events.append(payload)
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, sort_keys=True) + "\n")
        return payload

    def info(self, event: str, run_id: str, **fields: Any) -> dict[str, Any]:
        return self.log("INFO", event, run_id, **fields)

    def warning(self, event: str, run_id: str, **fields: Any) -> dict[str, Any]:
        return self.log("WARNING", event, run_id, **fields)

    def error(self, event: str, run_id: str, **fields: Any) -> dict[str, Any]:
        return self.log("ERROR", event, run_id, **fields)
