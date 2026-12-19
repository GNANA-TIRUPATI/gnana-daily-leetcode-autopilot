# Architecture Overview

## 12-Step Execution Pipeline (`DailyExecutionOrchestrator`)

```mermaid
flowchart TD
    S1["1. DateManager (Asia/Kolkata)"] --> S2["2. DailyChallengeResolver + ChallengeVerifier"]
    S2 -->|mismatch/unverified| F1["Halt: CHALLENGE_VERIFICATION_FAILED"]
    S2 -->|verified| S3["3. SubmissionFeasibilityChecker"]
    S3 -->|REAL_MODE & BLOCKED| F2["Halt: BLOCKED_UNSUPPORTED_SUBMISSION"]
    S3 -->|MOCK_MODE| S4["4. ProblemAnalyzer"]
    S4 --> S5["5. AlgorithmPlanner"]
    S5 --> S6["6. JavaSolutionEngine"]
    S6 --> S7["7-9. JavaCompiler + Independent Harness (<=3 repairs)"]
    S7 -->|fails after 3 repairs| F3["Halt: SOLUTION_VALIDATION_FAILED"]
    S7 -->|all tests pass| S10["10. SubmissionAdapter (Mock only)"]
    S10 --> S11["11. VerdictVerifier (MOCK_* vs Real Isolation)"]
    S11 --> S12["12. ExecutionHistoryStore + SubmissionHistoryStore"]
```

## Module Map

| Package | Responsibility |
| --- | --- |
| `gnana_autosubmitter/agent/` | `DateManager` (`Asia/Kolkata`), `ExecutionManager` (mode boundary), `DailyExecutionOrchestrator` |
| `gnana_autosubmitter/challenge/` | `DailyChallengeResolver`, `ChallengeVerifier`, `VerifiedOfficialChallengeProvider` (fail-closed), `FixtureChallengeProvider` (`MOCK_FIXTURE`) |
| `gnana_autosubmitter/intelligence/` | `ProblemAnalyzer`, `AlgorithmPlanner`, `JavaSolutionEngine` (pluggable backend + overflow-safe Java) |
| `gnana_autosubmitter/testing/` | `JavaCompiler`, `TestGenerator`, `JavaTestEngine` (independent `HarnessRunner.java`, 3-attempt repair loop) |
| `gnana_autosubmitter/submission/` | `SubmissionFeasibilityChecker`, `SubmissionAdapter`, `MockAuthService`, `MockJudgeServer`, `MockSubmissionAdapter`, `AuthorizedSubmissionAdapter` (disabled) |
| `gnana_autosubmitter/verification/` | `VerdictVerifier` (strictly separates `MOCK_*` and real verdicts; bounded polling) |
| `gnana_autosubmitter/storage/` | `ExecutionHistoryStore` and `SubmissionHistoryStore` with isolated `mock/` and `real/` JSONL ledgers |
| `gnana_autosubmitter/monitoring/` | `MaskedSecret`, `SecretRedactor`, `SecretManager`, `RateLimiter`, `FailureHandler`, `ExecutionLogger` |

## Completion Levels

| Level | Status | Notes |
| --- | --- | --- |
| Level 1 — Cloud infrastructure | **PARTIAL (INTERIM GITHUB ACTIONS)** | Antigravity Remote Agents UI is not yet active on the `AI Pro` account's `antigravity.google.com` view (`2026-12-19`). Owner-approved `.github/workflows/daily-mock-autosubmitter.yml` runs `DEVELOPMENT_MOCK_MODE` daily at `7:00 AM IST` on GitHub-hosted Ubuntu runners (no laptop needed, no secrets). Ready-to-attach Remote Agent spec remains in `automation/cloud_automation_spec.json`. |
| Level 2 — Autonomous solving (mock fixtures) | **IMPLEMENTED** | Date verification, problem analysis, algorithm planning, overflow-safe Java generation, compilation, independent test harness, and 3-attempt repair loop verified locally on JDK 25 & Python 3.14. Live official daily challenge fetch is blocked by policy (no official API). |
| Level 3 — Mock submission | **IMPLEMENTED** | Ephemeral dummy credentials, session expiry, `MOCK-XXXXXX` IDs, genuine Java evaluation in `MockJudgeServer`, fault injection, `MOCK_*` verdict verification, and duplicate/rate/secret controls verified. |
| Level 4 — Authorized real submission | **BLOCKED** | Outcome: `BLOCKED_UNSUPPORTED_SUBMISSION` (`docs/FEASIBILITY_REPORT.md`). Adapter remains fail-closed until an official permitted API, secure auth, owner approval, and end-to-end safeguards exist. |
