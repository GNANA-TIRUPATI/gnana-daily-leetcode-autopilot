"""Official LeetCode policy and submission feasibility gate."""

from __future__ import annotations

from datetime import datetime, timezone

from gnana_autosubmitter.config import FeasibilityStatus
from gnana_autosubmitter.models import FeasibilityReport


class SubmissionFeasibilityChecker:
    """Reports the audited official submission feasibility outcome.

    Evidence documented in docs/FEASIBILITY_REPORT.md (audited 2026-12-19):
      - No official public REST/GraphQL developer API or OAuth integration exists.
      - https://leetcode.com/robots.txt explicitly disallows /submissions, /api/,
        /*/api, /problems/*/interpret_solution, and /problems/*/submit.
      - LeetCode Terms of Service prohibit crawling/scraping/spidering,
        reverse engineering, and automated processes operating while logged out.
    """

    def check(self) -> FeasibilityReport:
        return FeasibilityReport(
            status=FeasibilityStatus.BLOCKED_UNSUPPORTED_SUBMISSION,
            official_api_available=False,
            oauth_available=False,
            tos_permits_unattended_submission=False,
            robots_permits_submit_endpoint=False,
            reasons=(
                "No official public LeetCode submission API or developer OAuth flow exists.",
                "robots.txt disallows /submissions, /api/, /*/api, /problems/*/interpret_solution, and /problems/*/submit.",
                "Terms of Service prohibit crawling, scraping, reverse engineering, and processes operating while not logged into the platform.",
                "Unofficial private endpoints, copied session cookies, and password collection are prohibited by security policy.",
            ),
            checked_at_utc=datetime.now(timezone.utc).isoformat(),
        )
