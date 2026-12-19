"""CLI entry point for GNANA AutoSubmitter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from gnana_autosubmitter.agent.orchestrator import build_default_orchestrator
from gnana_autosubmitter.config import ExecutionMode, RuntimeConfig
from gnana_autosubmitter.submission.feasibility import SubmissionFeasibilityChecker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gnana-autosubmitter",
        description="GNANA Autonomous LeetCode AutoSubmitter (mock-first, policy-gated).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Run the 12-step daily execution pipeline.")
    run_p.add_argument(
        "--mode",
        choices=[m.value for m in ExecutionMode],
        default=ExecutionMode.DEVELOPMENT_MOCK_MODE.value,
        help="Execution mode (defaults to DEVELOPMENT_MOCK_MODE).",
    )
    run_p.add_argument("--fixture-dir", type=Path, default=Path("fixtures/mock_challenges"))
    run_p.add_argument("--fixture-file", type=str, default=None)
    run_p.add_argument("--state-dir", type=Path, default=Path("state"))
    run_p.add_argument("--output-dir", type=Path, default=Path("reports"))
    run_p.add_argument("--no-report-file", action="store_true")

    sub.add_parser("feasibility", help="Print the official LeetCode submission feasibility verdict.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "feasibility":
        report = SubmissionFeasibilityChecker().check()
        print(
            json.dumps(
                {
                    "status": report.status.value,
                    "official_api_available": report.official_api_available,
                    "oauth_available": report.oauth_available,
                    "tos_permits_unattended_submission": report.tos_permits_unattended_submission,
                    "robots_permits_submit_endpoint": report.robots_permits_submit_endpoint,
                    "reasons": list(report.reasons),
                    "checked_at_utc": report.checked_at_utc,
                },
                indent=2,
            )
        )
        return 0

    if args.command == "run":
        cfg = RuntimeConfig(
            execution_mode=ExecutionMode(args.mode),
            state_dir=args.state_dir,
            reports_dir=args.output_dir,
            fixture_dir=args.fixture_dir,
        )
        orchestrator = build_default_orchestrator(cfg, fixture_file=args.fixture_file)
        report = orchestrator.run_daily(write_report_file=not args.no_report_file)
        print(json.dumps(report.to_dict(), indent=2))
        if report.status_code in {"COMPLETED_MOCK", "COMPLETED_REAL"}:
            return 0
        return 2

    return 1


if __name__ == "__main__":
    sys.exit(main())
