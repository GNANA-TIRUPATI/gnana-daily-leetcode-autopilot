"""TestGenerator: combines official examples with boundary and overflow edge cases."""

from __future__ import annotations

from gnana_autosubmitter.models import ChallengeRecord, ExampleCase


class TestGenerator:
    """Produces comprehensive test suites covering examples, boundaries, and overflow."""

    def generate(self, challenge: ChallengeRecord) -> list[ExampleCase]:
        cases: list[ExampleCase] = list(challenge.examples)
        ptype = challenge.problem_type

        if ptype == "two_sum":
            cases.extend(
                [
                    ExampleCase(
                        name="edge_min_length_negatives",
                        args={"nums": [-10, 7], "target": -3},
                        expected=[0, 1],
                        origin="generated_edge",
                    ),
                    ExampleCase(
                        name="edge_duplicate_values",
                        args={"nums": [3, 3], "target": 6},
                        expected=[0, 1],
                        origin="generated_edge",
                    ),
                    ExampleCase(
                        name="edge_zero_values",
                        args={"nums": [0, 4, 3, 0], "target": 0},
                        expected=[0, 3],
                        origin="generated_edge",
                    ),
                    ExampleCase(
                        name="edge_extreme_int_overflow_guard",
                        args={"nums": [1_000_000_000, -1_000_000_000, 5], "target": 0},
                        expected=[0, 1],
                        origin="generated_overflow",
                    ),
                ]
            )
        elif ptype == "valid_parentheses":
            cases.extend(
                [
                    ExampleCase(name="edge_empty_string", args={"s": ""}, expected=True, origin="generated_edge"),
                    ExampleCase(name="edge_single_open", args={"s": "("}, expected=False, origin="generated_edge"),
                    ExampleCase(name="edge_single_close", args={"s": "]"}, expected=False, origin="generated_edge"),
                    ExampleCase(name="edge_nested_valid", args={"s": "{[()]}"}, expected=True, origin="generated_edge"),
                    ExampleCase(name="edge_crossed_invalid", args={"s": "([)]"}, expected=False, origin="generated_edge"),
                    ExampleCase(name="edge_long_valid", args={"s": "(" * 500 + ")" * 500}, expected=True, origin="generated_max_boundary"),
                ]
            )
        elif ptype == "maximum_subarray":
            cases.extend(
                [
                    ExampleCase(name="edge_single_element", args={"nums": [42]}, expected=42, origin="generated_edge"),
                    ExampleCase(name="edge_all_negative", args={"nums": [-8, -3, -6, -2, -5, -4]}, expected=-2, origin="generated_edge"),
                    ExampleCase(name="edge_all_zero", args={"nums": [0, 0, 0]}, expected=0, origin="generated_edge"),
                    ExampleCase(name="edge_large_values", args={"nums": [1_000_000_000, 1_000_000_000, -500_000_000]}, expected=2_000_000_000, origin="generated_overflow"),
                ]
            )
        elif ptype == "binary_search":
            cases.extend(
                [
                    ExampleCase(name="edge_empty_array", args={"nums": [], "target": 1}, expected=-1, origin="generated_edge"),
                    ExampleCase(name="edge_single_match", args={"nums": [7], "target": 7}, expected=0, origin="generated_edge"),
                    ExampleCase(name="edge_single_miss", args={"nums": [7], "target": 8}, expected=-1, origin="generated_edge"),
                    ExampleCase(name="edge_first_index", args={"nums": [-10, -5, 0, 5, 10], "target": -10}, expected=0, origin="generated_boundary"),
                    ExampleCase(name="edge_last_index", args={"nums": [-10, -5, 0, 5, 10], "target": 10}, expected=4, origin="generated_boundary"),
                    ExampleCase(name="edge_int_min_max", args={"nums": [-2147483648, 0, 2147483647], "target": 2147483647}, expected=2, origin="generated_overflow"),
                ]
            )
        elif ptype == "buy_sell_stock":
            cases.extend(
                [
                    ExampleCase(name="edge_single_price", args={"prices": [5]}, expected=0, origin="generated_edge"),
                    ExampleCase(name="edge_strictly_decreasing", args={"prices": [10, 8, 6, 4, 1]}, expected=0, origin="generated_edge"),
                    ExampleCase(name="edge_flat_prices", args={"prices": [3, 3, 3, 3]}, expected=0, origin="generated_edge"),
                    ExampleCase(name="edge_max_int_price", args={"prices": [0, 2147483647]}, expected=2147483647, origin="generated_overflow"),
                ]
            )
        elif ptype == "subarray_sum_equals_k":
            cases.extend(
                [
                    ExampleCase(name="edge_single_match", args={"nums": [5], "k": 5}, expected=1, origin="generated_edge"),
                    ExampleCase(name="edge_negatives_cancel", args={"nums": [1, -1, 0], "k": 0}, expected=3, origin="generated_edge"),
                    ExampleCase(name="edge_all_zeros", args={"nums": [0, 0, 0], "k": 0}, expected=6, origin="generated_boundary"),
                    ExampleCase(name="edge_large_prefix_cancel", args={"nums": [1_000_000_000, 1_000_000_000, -1_000_000_000, -1_000_000_000], "k": 0}, expected=2, origin="generated_overflow"),
                ]
            )

        return cases
