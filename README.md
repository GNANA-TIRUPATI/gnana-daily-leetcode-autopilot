# GNANA — Autonomous LeetCode AutoSubmitter

A modular, security-first, policy-gated Java problem-solving and mock submission framework designed for **GNANA-TIRUPATI/gnana-daily-leetcode-autopilot**.

## Current Completion Status (Honest Reporting)

| Level | Description | Status |
| --- | --- | --- |
| **Level 1** | Google-managed cloud infrastructure (`7:00 AM IST` Remote Agent Automation, laptop off) | **Remote Agents Blocked; Interim GitHub Actions Mock Schedule Active** — Live check on `antigravity.google.com` (`2026-12-19`) showed `AI Pro account` with only `Remote Control Instances` (`/automations` 404). Owner approved [daily-mock-autosubmitter.yml](.github/workflows/daily-mock-autosubmitter.yml) for daily `7:00 AM IST` `DEVELOPMENT_MOCK_MODE` cloud runs in the interim. See [docs/CLOUD_AUTOMATION_SETUP.md](docs/CLOUD_AUTOMATION_SETUP.md). |
| **Level 2** | Autonomous solving (date verification, analysis, algorithm planning, Java codegen, compilation, independent tests, 3-attempt repair) | **Implemented (Mock Fixtures)** — Verified end-to-end on real `javac`/`java` across 6 algorithmic problem types. Live official challenge fetching is policy-blocked (no official API). |
| **Level 3** | Mock submission (dummy auth, session expiry, `MOCK_JUDGE`, `MOCK_*` verdict verification, fault handling, secret masking) | **Implemented & Tested** — Runs strictly in `DEVELOPMENT_MOCK_MODE` with isolated mock/real ledgers. |
| **Level 4** | Authorized real LeetCode submission & real verdict verification | **Blocked (`BLOCKED_UNSUPPORTED_SUBMISSION`)** — See [docs/FEASIBILITY_REPORT.md](docs/FEASIBILITY_REPORT.md). |

## Official LeetCode Policy Feasibility Outcome

**`BLOCKED_UNSUPPORTED_SUBMISSION`**

- LeetCode provides **no official public developer API**, OAuth authorization flow, or Daily Challenge RSS feed.
- `https://leetcode.com/robots.txt` explicitly disallows `/submissions`, `/api/`, `/*/api`, `/problems/*/interpret_solution`, and `/problems/*/submit`.
- LeetCode's Terms of Service prohibit crawling/scraping/spidering, reverse engineering, and automated processes operating while not logged into the platform.
- `AuthorizedSubmissionAdapter` remains **fail-closed and disabled**. Do **not** add real passwords, `LEETCODE_SESSION`, `csrftoken`, or unofficial private endpoints to this repository.

## Preserved Repository Assets

- [`scripts/validate_java.sh`](scripts/validate_java.sh) — standalone Java compile/run validator (preserved unchanged).
- [`solutions/`](solutions/README.md) — standalone Java solution directory (preserved).
- [`reports/`](reports/) — execution report output directory (generated files remain gitignored).
- [`.github/workflows/daily.yml`](.github/workflows/daily.yml) — retained as cloud CI validation (`push`, `pull_request`, `workflow_dispatch`) running both `scripts/validate_java.sh` and the Python/Java mock integration test suite. The previous **8:00 PM IST** cron schedule was retired to avoid conflicting daily schedules with the **7:00 AM IST** Antigravity cloud automation spec.

## Quick Start (Mock Mode Only)

Requirements: **Python 3.11+** and **JDK 21+** (`java`, `javac`). Zero mandatory runtime pip packages.

```bash
# 1. Verify official submission feasibility status
python -m gnana_autosubmitter feasibility

# 2. Run the 12-step pipeline in DEVELOPMENT_MOCK_MODE
python -m gnana_autosubmitter run --mode DEVELOPMENT_MOCK_MODE

# 3. Run the comprehensive mock integration test suite (all 16 scenarios)
python -m pytest -v

# 4. Run preserved standalone Java validation script (Linux/macOS/Git Bash)
bash scripts/validate_java.sh
```

> Use `python3` instead of `python` on Linux/macOS containers.

## Project Structure

```text
.
├── .agents/environment.json         # Antigravity Remote Agent container setup
├── .github/workflows/daily.yml      # CI validation (Java + mock integration tests)
├── automation/
│   └── cloud_automation_spec.json   # 7:00 AM IST Remote Agent schedule specification
├── docs/
│   ├── ARCHITECTURE.md              # Pipeline diagram, modules & completion levels
│   ├── CLOUD_AUTOMATION_SETUP.md    # Phase 1 & 2 audit & cloud setup guide
│   └── FEASIBILITY_REPORT.md        # Phase 3 official policy feasibility report
├── fixtures/mock_challenges/        # Clearly labelled MOCK_FIXTURE challenge specs
├── gnana_autosubmitter/             # Modular Python package (zero runtime deps)
│   ├── agent/                       # DateManager, ExecutionManager, DailyExecutionOrchestrator
│   ├── challenge/                   # DailyChallengeResolver, ChallengeVerifier
│   ├── intelligence/                # ProblemAnalyzer, AlgorithmPlanner, JavaSolutionEngine
│   ├── testing/                     # JavaCompiler, TestGenerator, JavaTestEngine
│   ├── submission/                  # FeasibilityChecker, MockAuth, MockJudge, adapters
│   ├── verification/                # VerdictVerifier (strict mock/real separation)
│   ├── storage/                     # Isolated mock/ and real/ JSONL history stores
│   └── monitoring/                  # MaskedSecret, SecretRedactor, RateLimiter, FailureHandler
├── reports/                         # Generated reports (gitignored except .gitkeep)
├── scripts/validate_java.sh         # Preserved standalone Java validator
├── solutions/                       # Preserved standalone Java solutions directory
├── tests/                           # 16-scenario mock integration test suite
├── AGENTS.md                        # Guardrails loaded automatically by Remote Agents
├── pyproject.toml
└── requirements.txt
```

## Documentation

- [Official Feasibility Report](docs/FEASIBILITY_REPORT.md)
- [Cloud Automation Audit & Setup](docs/CLOUD_AUTOMATION_SETUP.md)
- [Architecture & Module Map](docs/ARCHITECTURE.md)
