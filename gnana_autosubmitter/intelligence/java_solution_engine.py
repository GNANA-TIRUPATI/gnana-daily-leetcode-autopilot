"""JavaSolutionEngine: produces LeetCode-compatible, overflow-safe Java code."""

from __future__ import annotations

import subprocess
from abc import ABC, abstractmethod

from gnana_autosubmitter.models import (
    AlgorithmPlan,
    ChallengeRecord,
    JavaSolution,
    ProblemAnalysis,
)
from gnana_autosubmitter.monitoring.security import SecretRedactor


def detect_javac_version() -> str:
    try:
        proc = subprocess.run(
            ["javac", "-version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        out = (proc.stdout or proc.stderr).strip()
        return out or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


_JAVA_SOLUTIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "two_sum": (
        """import java.util.HashMap;
import java.util.Map;

class Solution {
    public int[] twoSum(int[] nums, int target) {
        Map<Long, Integer> seen = new HashMap<>(nums.length * 2 + 1);
        for (int i = 0; i < nums.length; i++) {
            long complement = (long) target - (long) nums[i];
            Integer prevIndex = seen.get(complement);
            if (prevIndex != null) {
                return new int[] { prevIndex, i };
            }
            seen.put((long) nums[i], i);
        }
        throw new IllegalArgumentException("No valid two-sum pair exists");
    }
}
""",
        ("Uses HashMap<Long, Integer> to prevent 32-bit overflow when computing target - nums[i].",),
    ),
    "valid_parentheses": (
        """class Solution {
    public boolean isValid(String s) {
        int n = s.length();
        if ((n & 1) == 1) {
            return false;
        }
        char[] stack = new char[n];
        int top = 0;
        for (int i = 0; i < n; i++) {
            char ch = s.charAt(i);
            if (ch == '(' || ch == '[' || ch == '{') {
                stack[top++] = ch;
            } else {
                if (top == 0) {
                    return false;
                }
                char open = stack[--top];
                if ((ch == ')' && open != '(')
                        || (ch == ']' && open != '[')
                        || (ch == '}' && open != '{')) {
                    return false;
                }
            }
        }
        return top == 0;
    }
}
""",
        ("Primitive char[] stack eliminates boxing overhead and handles empty/odd lengths.",),
    ),
    "maximum_subarray": (
        """class Solution {
    public int maxSubArray(int[] nums) {
        if (nums == null || nums.length == 0) {
            throw new IllegalArgumentException("Input array must be non-empty");
        }
        long current = nums[0];
        long best = nums[0];
        for (int i = 1; i < nums.length; i++) {
            long val = nums[i];
            current = Math.max(val, current + val);
            best = Math.max(best, current);
        }
        return Math.toIntExact(best);
    }
}
""",
        ("Kadane's algorithm using long accumulators handles all-negative arrays and flags int overflow via Math.toIntExact.",),
    ),
    "binary_search": (
        """class Solution {
    public int search(int[] nums, int target) {
        int lo = 0;
        int hi = nums.length - 1;
        while (lo <= hi) {
            int mid = lo + ((hi - lo) >>> 1);
            int value = nums[mid];
            if (value == target) {
                return mid;
            }
            if (value < target) {
                lo = mid + 1;
            } else {
                hi = mid - 1;
            }
        }
        return -1;
    }
}
""",
        ("Uses overflow-safe midpoint lo + ((hi - lo) >>> 1).",),
    ),
    "buy_sell_stock": (
        """class Solution {
    public int maxProfit(int[] prices) {
        if (prices == null || prices.length < 2) {
            return 0;
        }
        long minPrice = prices[0];
        long bestProfit = 0L;
        for (int i = 1; i < prices.length; i++) {
            long price = prices[i];
            long profit = price - minPrice;
            if (profit > bestProfit) {
                bestProfit = profit;
            }
            if (price < minPrice) {
                minPrice = price;
            }
        }
        return Math.toIntExact(bestProfit);
    }
}
""",
        ("Tracks long minPrice and bestProfit to avoid subtraction overflow.",),
    ),
    "subarray_sum_equals_k": (
        """import java.util.HashMap;
import java.util.Map;

class Solution {
    public int subarraySum(int[] nums, int k) {
        Map<Long, Integer> freq = new HashMap<>();
        freq.put(0L, 1);
        long prefix = 0L;
        int count = 0;
        for (int num : nums) {
            prefix += num;
            count += freq.getOrDefault(prefix - k, 0);
            freq.merge(prefix, 1, Integer::sum);
        }
        return count;
    }
}
""",
        ("Prefix sum with HashMap<Long, Integer> correctly handles negative values and large sums.",),
    ),
}


class SolutionGeneratorBackend(ABC):
    """Interface for AI / agent / deterministic Java code generators."""

    @abstractmethod
    def generate(
        self,
        challenge: ChallengeRecord,
        analysis: ProblemAnalysis,
        plan: AlgorithmPlan,
        redactor: SecretRedactor,
    ) -> tuple[str, tuple[str, ...]]:
        """Return (java_source, notes)."""

    @abstractmethod
    def repair(
        self,
        challenge: ChallengeRecord,
        current_source: str,
        diagnosis: str,
        attempt: int,
        redactor: SecretRedactor,
    ) -> tuple[str, tuple[str, ...]]:
        """Return repaired (java_source, notes)."""


class DeterministicReferenceBackend(SolutionGeneratorBackend):
    """Reference algorithmic Java implementations for supported problem types."""

    def generate(
        self,
        challenge: ChallengeRecord,
        analysis: ProblemAnalysis,
        plan: AlgorithmPlan,
        redactor: SecretRedactor,
    ) -> tuple[str, tuple[str, ...]]:
        entry = _JAVA_SOLUTIONS.get(challenge.problem_type)
        if entry is None:
            raise NotImplementedError(
                f"No deterministic Java solution available for problem_type={challenge.problem_type!r}. "
                "Provide an AgentRuntimeBackend implementation."
            )
        # Ensure no secret patterns ever enter generated source comments/code.
        code, notes = entry
        return (redactor.redact_text(code), notes)

    def repair(
        self,
        challenge: ChallengeRecord,
        current_source: str,
        diagnosis: str,
        attempt: int,
        redactor: SecretRedactor,
    ) -> tuple[str, tuple[str, ...]]:
        safe_diag = redactor.redact_text(diagnosis)
        entry = _JAVA_SOLUTIONS.get(challenge.problem_type)
        if entry is None:
            return (current_source, (f"Repair attempt {attempt} had no reference patch: {safe_diag}",))
        repaired_code, base_notes = entry
        return (
            repaired_code,
            base_notes + (f"Repaired on attempt {attempt} after diagnosis: {safe_diag[:200]}",),
        )


class JavaSolutionEngine:
    """High-level generator coordinating signature metadata, Java version, and backend."""

    def __init__(self, backend: SolutionGeneratorBackend | None = None) -> None:
        self.backend = backend or DeterministicReferenceBackend()
        self.redactor = SecretRedactor()
        self._java_version = detect_javac_version()

    def build_sanitized_prompt(
        self,
        challenge: ChallengeRecord,
        analysis: ProblemAnalysis,
        plan: AlgorithmPlan,
    ) -> str:
        """Build a secret-scrubbed prompt safe to pass to an external AI model backend."""
        raw = (
            f"Problem #{challenge.problem_number}: {challenge.title}\n"
            f"Statement: {analysis.statement}\n"
            f"Input: {analysis.input_format}\n"
            f"Output: {analysis.output_format}\n"
            f"Constraints: {list(analysis.constraints)}\n"
            f"Algorithm: {plan.selected_algorithm} ({plan.time_complexity}, {plan.space_complexity})\n"
            f"Target Java signature: {challenge.signature.class_name}.{challenge.signature.method_name}\n"
        )
        return self.redactor.redact_text(raw)

    def generate(
        self,
        challenge: ChallengeRecord,
        analysis: ProblemAnalysis,
        plan: AlgorithmPlan,
    ) -> JavaSolution:
        source, notes = self.backend.generate(challenge, analysis, plan, self.redactor)
        return JavaSolution(
            class_name=challenge.signature.class_name,
            method_name=challenge.signature.method_name,
            java_source=source,
            java_version=self._java_version,
            time_complexity=plan.time_complexity,
            space_complexity=plan.space_complexity,
            algorithm_name=plan.selected_algorithm,
            attempt=1,
            overflow_safe=True,
            notes=notes,
        )

    def repair(
        self,
        challenge: ChallengeRecord,
        previous: JavaSolution,
        diagnosis: str,
        next_attempt: int,
    ) -> JavaSolution:
        source, notes = self.backend.repair(
            challenge,
            previous.java_source,
            diagnosis,
            next_attempt,
            self.redactor,
        )
        return JavaSolution(
            class_name=previous.class_name,
            method_name=previous.method_name,
            java_source=source,
            java_version=self._java_version,
            time_complexity=previous.time_complexity,
            space_complexity=previous.space_complexity,
            algorithm_name=previous.algorithm_name,
            attempt=next_attempt,
            overflow_safe=previous.overflow_safe,
            notes=notes,
        )
