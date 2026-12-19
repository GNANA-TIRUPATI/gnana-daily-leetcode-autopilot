# Official LeetCode Policy & Submission Feasibility Report

**Project:** GNANA — Autonomous LeetCode AutoSubmitter  
**Repository:** `GNANA-TIRUPATI/gnana-daily-leetcode-autopilot`  
**Assessment Date:** 2026-12-19 (`Asia/Kolkata`)  
**Outcome:** **`BLOCKED_UNSUPPORTED_SUBMISSION`**

---

## Executive Decision

Unattended, automated submission of solutions to a real LeetCode account **is NOT permitted or officially supported** based on publicly available LeetCode Terms of Service, `robots.txt` directives, and the absence of any official public submission API or OAuth integration.

Per project security and policy rules:

- Real LeetCode account authentication and submission **STOP here**.
- `AuthorizedSubmissionAdapter` remains **permanently disabled** and returns `BLOCKED_UNSUPPORTED_SUBMISSION`.
- No scraping, crawling, reverse-engineered private GraphQL endpoints, copied browser session cookies (`LEETCODE_SESSION` / `csrftoken`), password collection, or anti-bot bypasses are implemented.
- All development, validation, and integration testing run strictly in `DEVELOPMENT_MOCK_MODE` against `MOCK_JUDGE`.

---

## Evidence Reviewed

### 1. Official Public API & OAuth Status

| Capability | Official Support | Notes |
| --- | --- | --- |
| Public REST or GraphQL Developer API | **Not Available** | LeetCode publishes no official third-party developer portal, API documentation, or SLA for external integrations. |
| OAuth / Third-Party App Authorization | **Not Available** | No documented OAuth 2.0 consent or delegated token flow exists for external applications. |
| Official Submission API | **Not Available** | No sanctioned endpoint exists for unattended code submission or verdict retrieval. |
| Official Daily Challenge RSS / Public Feed | **Not Available** | No official public RSS/JSON feed for the Daily Coding Challenge was found. |
| Official Third-Party Extensions | **Not Available** | Popular tools such as `LeetCode-OpenSource/vscode-leetcode` are community projects relying on undocumented endpoints and user session cookies, not an officially sanctioned unattended cloud API. |

### 2. LeetCode `robots.txt` (Directly Inspected 2026-12-19)

A direct unauthenticated request to `https://leetcode.com/robots.txt` returned:

```text
User-agent: *
Allow: /accounts/login
Allow: /accounts/signup
Disallow: /submissions
Disallow: /api/
Disallow: /*/api
Disallow: /problems/random-one-question
Disallow: /accounts
Disallow: /contest/*/problems
Disallow: /playground
Disallow: /subscription
Disallow: /list
Disallow: /notes
Disallow: /session
Disallow: /progress
Disallow: /points
Disallow: /library
Disallow: /forums
Disallow: /discuss/index.php
Disallow: /problems/*/interpret_solution
Disallow: /problems/*/submit
```

Notable explicit disallows for automated agents:

- `/submissions`
- `/api/` and `/*/api`
- `/problems/*/interpret_solution`
- `/problems/*/submit`

### 3. LeetCode Terms of Service (`https://leetcode.com/terms/`)

Direct automated HTTP retrieval of `https://leetcode.com/terms/` returned a **Cloudflare challenge**. Consistent with our security guidelines, the challenge was **not** bypassed or solved programmatically.

Verification via public web search results citing `https://leetcode.com/terms/` (and corroborated by the repository's pre-existing `README.md`) confirms that LeetCode's Terms of Service explicitly prohibit:

- Automated processes operating while the user is not logged into the platform (*"any process that operates while you are not logged into the platform or that interferes with the Service's operation..."*).
- Automated data extraction activities (*"crawling," "scraping," or "spidering"*).
- Reverse engineering or attempting to discover underlying source code/ideas of the Service.

> **Verification Note:** Because automated retrieval of `https://leetcode.com/terms/` hit a Cloudflare gate, please review the Terms of Service directly in a normal browser if you require a full legal reading before considering any future policy re-check.

### 4. Evaluation of Prohibited Alternatives

| Approach | Status | Reason Rejected |
| --- | --- | --- |
| Calling internal `leetcode.com/graphql` | **Rejected** | Undocumented internal frontend endpoint; not an officially authorized public API. |
| POSTing to `/problems/{slug}/submit/` with cookies | **Rejected** | Explicitly disallowed in `robots.txt`; relies on copied browser cookies (`LEETCODE_SESSION`, `csrftoken`). |
| Storing account username/password | **Rejected** | Never requested, never stored, violates least-privilege & security policy. |
| Headless browser / CAPTCHA solving | **Rejected** | Prohibited anti-bot circumvention and ToS violation. |
| Third-party RapidAPI / Apify scrapers | **Rejected** | Wraps unauthorized scraping; unverified provenance for official challenge dates. |
| Manual authenticated browser session assumption | **Rejected** | An interactive browser session does not authorize unattended cloud submission. |

---

## Impact on System Components

| Component | Behavior Under `BLOCKED_UNSUPPORTED_SUBMISSION` |
| --- | --- |
| `SubmissionFeasibilityChecker` | Returns `BLOCKED_UNSUPPORTED_SUBMISSION` with structured evidence codes. |
| `DailyChallengeResolver` | Uses `VerifiedOfficialChallengeProvider` (returns `CHALLENGE_VERIFICATION_FAILED` with policy blocker reason) in real mode; uses clearly tagged `FixtureChallengeProvider` (`MOCK_FIXTURE`) in `DEVELOPMENT_MOCK_MODE`. |
| `AuthorizedSubmissionAdapter` | Disabled; rejects every submission request with `BLOCKED_UNSUPPORTED_SUBMISSION`. |
| `MockSubmissionAdapter` | Active in `DEVELOPMENT_MOCK_MODE` only; authenticates against `MockAuthService` using runtime-generated dummy values and submits to `MockJudgeServer`. |
| `VerdictVerifier` | Enforces strict separation between `MOCK_JUDGE` (`MOCK_ACCEPTED`, etc.) and `REAL_LEETCODE` (`ACCEPTED`, etc.). |

---

## Conditions Required to Re-Evaluate (`AUTHORIZED_SUBMISSION_AVAILABLE`)

The real submission adapter may **only** be enabled in the future if **all four** conditions are satisfied:

1. **Official Mechanism Verified:** LeetCode publishes an official public API / OAuth developer integration (or issues explicit written permission) covering daily challenge retrieval and unattended code submission.
2. **Secure Authorization Configured:** Approved OAuth or masked host-scoped secret mechanism (never plain-text passwords or copied browser cookies) is stored in Google-managed cloud secrets (e.g., Antigravity Network secrets).
3. **Explicit User Approval:** The repository owner explicitly records approval to transition out of `DEVELOPMENT_MOCK_MODE`.
4. **End-to-End Safeguards Pass:** Duplicate-submission protection, date-mismatch protection, rate limiting, secret masking, and audit logging pass verification against the official sandbox/approved test account.

---

## Possible Outcomes Legend

- `AUTHORIZED_SUBMISSION_AVAILABLE` — Official, permitted submission API verified.
- `AUTHORIZATION_REQUIRED` — Official API exists but awaits user OAuth/grant.
- **`BLOCKED_UNSUPPORTED_SUBMISSION`** *(current outcome)* — No officially permitted unattended submission mechanism exists; real submission stopped.
