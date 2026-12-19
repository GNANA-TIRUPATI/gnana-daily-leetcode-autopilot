"""ProblemAnalyzer: extracts structured problem semantics without inventing data."""

from __future__ import annotations

import re

from gnana_autosubmitter.models import ChallengeRecord, ProblemAnalysis


_OVERFLOW_HINT_RE = re.compile(r"(10\^9|10\^10|10\^12|10\^18|2\^31|sum|product|subarray)", re.I)


class ProblemAnalyzer:
    """Extracts problem statement, I/O formats, constraints, examples, and edge cases."""

    def analyze(self, challenge: ChallengeRecord) -> ProblemAnalysis:
        missing: list[str] = []
        if not challenge.problem_statement.strip():
            missing.append("problem_statement")
        if not challenge.input_format.strip():
            missing.append("input_format")
        if not challenge.output_format.strip():
            missing.append("output_format")
        if not challenge.constraints:
            missing.append("constraints")
        if not challenge.examples:
            missing.append("examples")

        # Derive conservative edge-case checklist solely from declared metadata.
        edge_cases: list[str] = list(challenge.edge_case_notes)
        for param in challenge.signature.parameters:
            if param.min_length is not None:
                edge_cases.append(f"{param.name}: minimum length ({param.min_length})")
            if param.min_value is not None:
                edge_cases.append(f"{param.name}: minimum value ({param.min_value})")
            if param.max_value is not None:
                edge_cases.append(f"{param.name}: maximum value ({param.max_value})")
            if param.java_type == "int[]":
                edge_cases.append(f"{param.name}: duplicate values, negatives, indexing boundaries")
            elif param.java_type == "String":
                edge_cases.append(f"{param.name}: odd/even length, unmatched/empty boundary")

        constraint_blob = " ".join(challenge.constraints) + " " + challenge.problem_statement
        requires_long = bool(_OVERFLOW_HINT_RE.search(constraint_blob))
        if requires_long:
            edge_cases.append("Potential 32-bit int overflow; use long for intermediate arithmetic")

        # Preserve order while deduplicating.
        deduped_edges = tuple(dict.fromkeys(edge_cases))

        return ProblemAnalysis(
            problem_number=challenge.problem_number,
            title=challenge.title,
            slug=challenge.slug,
            statement=challenge.problem_statement,
            input_format=challenge.input_format,
            output_format=challenge.output_format,
            constraints=challenge.constraints,
            official_examples=challenge.examples,
            edge_cases=deduped_edges,
            missing_fields=tuple(missing),
            requires_long_arithmetic=requires_long,
        )
