"""Independent JavaTestEngine / ValidationEngine with up to 3 repair attempts."""

from __future__ import annotations

import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from gnana_autosubmitter.config import (
    DEFAULT_COMPILE_TIMEOUT_SEC,
    DEFAULT_TEST_TIMEOUT_SEC,
    MAX_REPAIR_ATTEMPTS,
    RunStatusCode,
)
from gnana_autosubmitter.intelligence.java_solution_engine import JavaSolutionEngine
from gnana_autosubmitter.models import (
    ChallengeRecord,
    ExampleCase,
    JavaSolution,
    TestCaseResult,
    ValidationResult,
)
from gnana_autosubmitter.testing.java_compiler import JavaCompiler
from gnana_autosubmitter.testing.test_generator import TestGenerator


def _java_literal(value: Any, java_type: str) -> str:
    if java_type == "int":
        return str(int(value))
    if java_type == "long":
        return f"{int(value)}L"
    if java_type == "boolean":
        return "true" if value else "false"
    if java_type == "String":
        escaped = (
            str(value)
            .replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t")
        )
        return f'"{escaped}"'
    if java_type == "int[]":
        items = ", ".join(str(int(v)) for v in value)
        return f"new int[] {{ {items} }}"
    raise ValueError(f"Unsupported Java harness type: {java_type!r}")


def build_harness_source(challenge: ChallengeRecord, test_cases: list[ExampleCase]) -> str:
    """Build an independent Java test harness that invokes Solution.<method>."""
    sig = challenge.signature
    lines: list[str] = [
        "import java.util.Arrays;",
        "",
        "public class HarnessRunner {",
        "    private static String fmt(Object o) {",
        "        if (o instanceof int[] a) return Arrays.toString(a);",
        "        return String.valueOf(o);",
        "    }",
        "    private static boolean checkTwoSum(int[] nums, int target, int[] actual) {",
        "        if (actual == null || actual.length != 2) return false;",
        "        int i = actual[0], j = actual[1];",
        "        if (i == j || i < 0 || j < 0 || i >= nums.length || j >= nums.length) return false;",
        "        return ((long) nums[i] + (long) nums[j]) == (long) target;",
        "    }",
        "    public static void main(String[] args) {",
        f"        {sig.class_name} sol = new {sig.class_name}();",
        "        int failed = 0;",
    ]

    for idx, case in enumerate(test_cases):
        safe_name = case.name.replace("\\", "\\\\").replace('"', '\\"')
        safe_origin = case.origin.replace("\\", "\\\\").replace('"', '\\"')
        arg_decls: list[str] = []
        arg_names: list[str] = []
        for param in sig.parameters:
            var_name = f"p_{idx}_{param.name}"
            lit = _java_literal(case.args[param.name], param.java_type)
            arg_decls.append(f"            {param.java_type} {var_name} = {lit};")
            arg_names.append(var_name)

        exp_lit = _java_literal(case.expected, sig.return_java_type)
        call_expr = f"sol.{sig.method_name}({', '.join(arg_names)})"

        lines.append("        {")
        lines.append("            long _t0 = System.nanoTime();")
        lines.append("            try {")
        lines.extend(arg_decls)
        lines.append(f"                {sig.return_java_type} _actual = {call_expr};")
        lines.append(f"                {sig.return_java_type} _expected = {exp_lit};")

        if challenge.problem_type == "two_sum":
            cond = f"checkTwoSum(p_{idx}_nums, p_{idx}_target, _actual)"
        elif sig.return_java_type == "int[]":
            cond = "Arrays.equals(_expected, _actual)"
        else:
            cond = "_expected == _actual"

        lines.append(f"                boolean _ok = {cond};")
        lines.append("                long _ms = (System.nanoTime() - _t0) / 1_000_000L;")
        lines.append("                if (!_ok) failed++;")
        lines.append(
            f'                System.out.println("RESULT|" + "{safe_name}" + "|" + "{safe_origin}" + "|" + '
            '(_ok ? "PASS" : "FAIL") + "|" + fmt(_expected) + "|" + fmt(_actual) + "|" + _ms + "|");'
        )
        lines.append("            } catch (Throwable _ex) {")
        lines.append("                failed++;")
        lines.append("                long _ms = (System.nanoTime() - _t0) / 1_000_000L;")
        lines.append(
            '                String _err = (_ex.getClass().getSimpleName() + ": " + String.valueOf(_ex.getMessage())).replace(\'\\n\', \' \').replace(\'|\', \'/\');'
        )
        lines.append(
            f'                System.out.println("RESULT|" + "{safe_name}" + "|" + "{safe_origin}" + "|ERROR|" + '
            f'"{_escape_pipe(str(case.expected))}" + "|<exception>|" + _ms + "|" + _err);'
        )
        lines.append("            }")
        lines.append("        }")

    lines.append("        System.exit(failed == 0 ? 0 : 1);")
    lines.append("    }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _escape_pipe(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("|", "/")


class JavaTestEngine:
    """Compiles and validates Java solutions against an independent harness with repair loop."""

    def __init__(
        self,
        compiler: JavaCompiler | None = None,
        test_generator: TestGenerator | None = None,
        compile_timeout_sec: float = DEFAULT_COMPILE_TIMEOUT_SEC,
        test_timeout_sec: float = DEFAULT_TEST_TIMEOUT_SEC,
        max_repair_attempts: int = MAX_REPAIR_ATTEMPTS,
    ) -> None:
        self.compiler = compiler or JavaCompiler(timeout_sec=compile_timeout_sec)
        self.test_generator = test_generator or TestGenerator()
        self.test_timeout_sec = test_timeout_sec
        self.max_repair_attempts = max_repair_attempts

    def run_once(
        self,
        challenge: ChallengeRecord,
        solution: JavaSolution,
        test_cases: list[ExampleCase],
    ) -> tuple[bool, object, tuple[TestCaseResult, ...], str]:
        with tempfile.TemporaryDirectory(prefix="gnana_java_") as tmp:
            tmp_path = Path(tmp)
            sol_file = tmp_path / f"{challenge.signature.class_name}.java"
            harness_file = tmp_path / "HarnessRunner.java"
            out_dir = tmp_path / "classes"

            sol_file.write_text(solution.java_source, encoding="utf-8")
            harness_file.write_text(
                build_harness_source(challenge, test_cases),
                encoding="utf-8",
            )

            comp = self.compiler.compile_files([sol_file, harness_file], out_dir)
            if not comp.success:
                return (
                    False,
                    comp,
                    (),
                    f"COMPILATION_ERROR: {comp.stderr.strip() or comp.stdout.strip()}",
                )

            start = time.monotonic()
            try:
                proc = subprocess.run(
                    ["java", "-cp", str(out_dir), "HarnessRunner"],
                    capture_output=True,
                    text=True,
                    timeout=self.test_timeout_sec,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                elapsed_ms = int((time.monotonic() - start) * 1000)
                return (
                    False,
                    comp,
                    (
                        TestCaseResult(
                            name="suite_timeout",
                            passed=False,
                            origin="harness",
                            expected="completion within timeout",
                            actual="TIMED_OUT",
                            error=f"Exceeded {self.test_timeout_sec}s timeout",
                            duration_ms=elapsed_ms,
                        ),
                    ),
                    f"TIME_LIMIT_EXCEEDED: Harness exceeded {self.test_timeout_sec}s",
                )

            results: list[TestCaseResult] = []
            failures: list[str] = []
            for line in proc.stdout.splitlines():
                if not line.startswith("RESULT|"):
                    continue
                parts = line.split("|", 7)
                if len(parts) < 8:
                    continue
                _, name, origin, status, expected, actual, dur_s, err = parts
                passed = status == "PASS"
                results.append(
                    TestCaseResult(
                        name=name,
                        passed=passed,
                        origin=origin,
                        expected=expected,
                        actual=actual,
                        error=err,
                        duration_ms=int(dur_s) if dur_s.isdigit() else 0,
                    )
                )
                if not passed:
                    failures.append(f"{name}: expected={expected} actual={actual} {err}".strip())

            all_passed = (
                proc.returncode == 0
                and len(results) == len(test_cases)
                and all(r.passed for r in results)
            )
            diag = ""
            if not all_passed:
                if failures:
                    diag = "TEST_FAILURE: " + "; ".join(failures[:5])
                else:
                    diag = (
                        f"RUNTIME_ERROR: exit={proc.returncode} "
                        f"stderr={proc.stderr.strip()[:300]}"
                    )
            return (all_passed, comp, tuple(results), diag)

    def validate_with_repair(
        self,
        challenge: ChallengeRecord,
        initial_solution: JavaSolution,
        solution_engine: JavaSolutionEngine,
        extra_cases: list[ExampleCase] | None = None,
    ) -> ValidationResult:
        test_cases = list(self.test_generator.generate(challenge))
        if extra_cases:
            test_cases.extend(extra_cases)

        current = initial_solution
        diagnostics: list[str] = []
        last_comp = None
        last_results: tuple[TestCaseResult, ...] = ()

        for attempt_idx in range(0, self.max_repair_attempts + 1):
            passed, comp, results, diag = self.run_once(challenge, current, test_cases)
            last_comp = comp
            last_results = results
            if passed:
                return ValidationResult(
                    passed=True,
                    status_code="PASS",
                    compilation=comp,  # type: ignore[arg-type]
                    test_results=results,
                    attempts_used=attempt_idx,
                    final_solution=current,
                    diagnostics=tuple(diagnostics),
                )
            diagnostics.append(f"attempt_{attempt_idx}: {diag}")
            if attempt_idx >= self.max_repair_attempts:
                break
            current = solution_engine.repair(
                challenge=challenge,
                previous=current,
                diagnosis=diag,
                next_attempt=attempt_idx + 2,
            )

        return ValidationResult(
            passed=False,
            status_code=RunStatusCode.SOLUTION_VALIDATION_FAILED.value,
            compilation=last_comp,  # type: ignore[arg-type]
            test_results=last_results,
            attempts_used=self.max_repair_attempts,
            final_solution=current,
            diagnostics=tuple(diagnostics),
        )
