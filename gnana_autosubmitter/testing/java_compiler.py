"""JavaCompiler wrapper invoking javac inside isolated temporary directories."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from gnana_autosubmitter.config import DEFAULT_COMPILE_TIMEOUT_SEC
from gnana_autosubmitter.intelligence.java_solution_engine import detect_javac_version
from gnana_autosubmitter.models import CompilationResult


class JavaCompiler:
    """Compiles Java source files with UTF-8 encoding and timeout protection."""

    def __init__(self, timeout_sec: float = DEFAULT_COMPILE_TIMEOUT_SEC) -> None:
        self.timeout_sec = timeout_sec
        self.javac_version = detect_javac_version()

    def compile_files(
        self,
        java_files: list[Path],
        out_dir: Path,
    ) -> CompilationResult:
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = ("javac", "-encoding", "UTF-8", "-d", str(out_dir), *(str(f) for f in java_files))
        start = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_sec,
                check=False,
            )
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return CompilationResult(
                success=proc.returncode == 0,
                javac_version=self.javac_version,
                command=cmd,
                stdout=proc.stdout,
                stderr=proc.stderr,
                duration_ms=elapsed_ms,
                timed_out=False,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return CompilationResult(
                success=False,
                javac_version=self.javac_version,
                command=cmd,
                stdout=str(exc.stdout or ""),
                stderr=f"Compilation timed out after {self.timeout_sec}s",
                duration_ms=elapsed_ms,
                timed_out=True,
            )
        except OSError as exc:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return CompilationResult(
                success=False,
                javac_version=self.javac_version,
                command=cmd,
                stdout="",
                stderr=f"javac execution failed: {exc}",
                duration_ms=elapsed_ms,
                timed_out=False,
            )
