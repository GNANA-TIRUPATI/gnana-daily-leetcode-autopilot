"""AlgorithmPlanner: evaluates algorithmic paradigms and chooses optimal approach."""

from __future__ import annotations

from gnana_autosubmitter.models import AlgorithmPlan, ChallengeRecord, ProblemAnalysis


ALGORITHMIC_PARADIGMS: tuple[str, ...] = (
    "Arrays",
    "Strings",
    "HashMap",
    "HashSet",
    "Two Pointers",
    "Sliding Window",
    "Binary Search",
    "Sorting",
    "Recursion",
    "Backtracking",
    "Greedy",
    "Dynamic Programming",
    "Trees",
    "Graphs",
    "Heaps",
    "Tries",
    "Advanced Data Structures",
)


class AlgorithmPlanner:
    """Selects an efficient, constraint-aware Java algorithm plan."""

    _PLANS: dict[str, dict[str, object]] = {
        "two_sum": {
            "selected_algorithm": "Single-pass complement lookup with HashMap<Integer, Integer>",
            "category": "HashMap",
            "considered_approaches": ("Arrays (brute force)", "Sorting + Two Pointers", "HashMap"),
            "rejected_approaches": (
                "Brute force O(n^2) exceeds optimal time target",
                "Sorting loses original indices unless cloned O(n log n)",
            ),
            "rationale": "Single pass maps each seen value to its index and checks target - nums[i] using long arithmetic to avoid int overflow.",
            "time_complexity": "O(n)",
            "space_complexity": "O(n)",
            "overflow_considerations": "Compute complement as (long) target - (long) nums[i] before narrowing to int key range.",
        },
        "valid_parentheses": {
            "selected_algorithm": "Stack matching via ArrayDeque<Character> (primitive char[] stack)",
            "category": "Strings",
            "considered_approaches": ("Strings (repeated replace)", "Recursion", "ArrayDeque / char[] Stack"),
            "rejected_approaches": (
                "Repeated string replacement is O(n^2)",
                "Recursion risks StackOverflowError on long valid strings",
            ),
            "rationale": "Odd-length strings fail immediately; char[] stack gives zero boxing overhead and O(n) single pass.",
            "time_complexity": "O(n)",
            "space_complexity": "O(n)",
            "overflow_considerations": "No arithmetic overflow; guard top pointer against underflow.",
        },
        "maximum_subarray": {
            "selected_algorithm": "Kadane's Dynamic Programming scan",
            "category": "Dynamic Programming",
            "considered_approaches": ("Arrays (prefix pairs)", "Divide & Conquer", "Dynamic Programming (Kadane)"),
            "rejected_approaches": (
                "Nested loops O(n^2) time out for large n",
                "Divide & Conquer adds O(log n) recursion stack overhead",
            ),
            "rationale": "Track best subarray ending at index i in O(1) space, initializing with nums[0] to handle all-negative arrays correctly.",
            "time_complexity": "O(n)",
            "space_complexity": "O(1)",
            "overflow_considerations": "Use long for running sum and global max; convert carefully to return int.",
        },
        "binary_search": {
            "selected_algorithm": "Iterative Binary Search with overflow-safe midpoint",
            "category": "Binary Search",
            "considered_approaches": ("Arrays (linear scan)", "Recursion (binary search)", "Iterative Binary Search"),
            "rejected_approaches": (
                "Linear scan O(n) does not meet O(log n) requirement",
                "Recursive binary search uses O(log n) call stack",
            ),
            "rationale": "Sorted ascending input guarantees monotonic predicate; lo + (hi - lo) / 2 prevents midpoint overflow.",
            "time_complexity": "O(log n)",
            "space_complexity": "O(1)",
            "overflow_considerations": "Always compute mid = lo + ((hi - lo) >>> 1).",
        },
        "buy_sell_stock": {
            "selected_algorithm": "Single-pass Greedy minimum price tracking",
            "category": "Greedy",
            "considered_approaches": ("Arrays (all pairs)", "Dynamic Programming", "Greedy"),
            "rejected_approaches": ("All pairs O(n^2) is too slow for large arrays",),
            "rationale": "Maintain minimum purchase price seen so far and maximize price - minPrice with long arithmetic.",
            "time_complexity": "O(n)",
            "space_complexity": "O(1)",
            "overflow_considerations": "Compute profit as (long) price - minPrice to avoid overflow on extreme values.",
        },
        "subarray_sum_equals_k": {
            "selected_algorithm": "Prefix Sum frequency map with HashMap<Long, Integer>",
            "category": "HashMap",
            "considered_approaches": (
                "Arrays (brute force)",
                "Sliding Window",
                "Prefix Sum + HashMap",
            ),
            "rejected_approaches": (
                "Sliding Window fails when array contains negative integers",
                "Brute force O(n^2) exceeds constraints",
            ),
            "rationale": "Store running prefix sums as Long keys initialized with {0L: 1} to handle negative numbers and prevent int overflow.",
            "time_complexity": "O(n)",
            "space_complexity": "O(n)",
            "overflow_considerations": "Use long for prefix sum and HashMap<Long, Integer> keys; guard count updates.",
        },
    }

    def plan(self, challenge: ChallengeRecord, analysis: ProblemAnalysis) -> AlgorithmPlan:
        spec = self._PLANS.get(challenge.problem_type)
        if spec is None:
            return AlgorithmPlan(
                selected_algorithm="Requires LLM/human strategy for uncataloged problem type",
                category="Advanced Data Structures",
                considered_approaches=ALGORITHMIC_PARADIGMS,
                rejected_approaches=(),
                rationale=(
                    f"Problem type {challenge.problem_type!r} has no built-in deterministic "
                    "strategy; plug in an authorized AgentRuntimeBackend."
                ),
                time_complexity="UNKNOWN",
                space_complexity="UNKNOWN",
                overflow_considerations=(
                    "Use long for intermediate arithmetic when constraints approach 32-bit limits."
                    if analysis.requires_long_arithmetic
                    else "Verify constraints before selecting primitive widths."
                ),
            )
        return AlgorithmPlan(
            selected_algorithm=str(spec["selected_algorithm"]),
            category=str(spec["category"]),
            considered_approaches=tuple(spec["considered_approaches"]),  # type: ignore[arg-type]
            rejected_approaches=tuple(spec["rejected_approaches"]),  # type: ignore[arg-type]
            rationale=str(spec["rationale"]),
            time_complexity=str(spec["time_complexity"]),
            space_complexity=str(spec["space_complexity"]),
            overflow_considerations=str(spec["overflow_considerations"]),
        )
