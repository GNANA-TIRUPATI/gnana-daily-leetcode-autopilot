# Cloud Automation Audit & Setup Guide

**Target Schedule:** Daily at **7:00 AM IST** (`CRON_TZ=Asia/Kolkata 0 7 * * *`)  
**Target Execution Environment:** Google-managed Antigravity **Remote Agent** (laptop switched off)  
**Target Repository:** `https://github.com/GNANA-TIRUPATI/gnana-daily-leetcode-autopilot`

---

## Phase 1 — Environment & Antigravity Cloud Audit Results

Audited on `2026-12-19` (`Asia/Kolkata`):

| Capability | Audit Result | Detail |
| --- | --- | --- |
| Local OS / Runtime | Windows, local desktop session | Active workspace is `c:\Users\HP\Downloads\leet` (NOT a cloud Remote Agent container). |
| Java Runtime | Installed locally | `java 25.0.1 LTS` / `javac 25.0.1` locally; GitHub Actions CI uses Temurin JDK 21. |
| Python Runtime | Installed locally | `Python 3.14.0` (`python3` shim points to WindowsApps; use `python`). |
| Git & GitHub CLI | Installed & authenticated | `git 2.54.0`, `gh 2.101.0` logged in to `GNANA-TIRUPATI` (`repo`, `read:org`, `gist` scopes). |
| Antigravity CLI (`agy`) | `1.1.19` (outdated for Remote Agents CLI) | Installed `agy --help` does not include `--remote-agent` (documented for newer CLI `1.5.x+`). |
| Local Sidecar Manager | Not initialized | Documented read-only `GetSidecars` RPC returned `HTTP 400: failed_precondition: sidecar manager not initialized`. |
| Local `sidecar.json` Automations | **Rejected (laptop-dependent)** | Local `~/.gemini/config/sidecars/<id>/sidecar.json` runs only while this laptop is awake and online. Not installed so we do not silently switch to local execution. |
| Google-managed Remote Agent Cloud Automation | **Cannot be provisioned or verified from local session** | Cloud automations are managed on `antigravity.google.com` / Remote mode in Antigravity App and require an eligible plan (**Google AI Pro**, **Google AI Ultra**, or **Gemini Team / Workspace PAYG** with *Hosted remote agents* enabled by admin). Not available on Free, Google AI Plus, or Gemini Enterprise on GCP. This local agent session has no tool or API to read account plan tier or create a cloud automation on `antigravity.google.com`. |
| Cloud Secrets Management | Documented & ready for use when Remote Agents is enabled | Remote Agents provides **Network secrets** (proxy-injected, never exposed inside container) and **Environment variables** under **Settings > Environment** / `/credentials`. |
| Existing GitHub Actions Workflow | `daily.yml` (was 8:00 PM IST cron) | Active on `ubuntu-latest`; last scheduled run (`50368794024`) fired at `2026-12-18T19:12:33Z` (`00:42 IST` — delayed ~4h42m by Actions load). Retired its `0 20 * * *` daily cron to prevent overlapping daily schedules while preserving CI validation on `push`, `pull_request`, and `workflow_dispatch`. |

> **Important Status:** Level 1 (Google-managed cloud automation active & laptop-independent run verified) is **NOT YET ACTIVE**. No local-only sidecar fallback was silently installed.

---

## Why No Overlapping GitHub Actions Daily Cron Was Kept

The original repository had `.github/workflows/daily.yml` running daily at **8:00 PM IST** (`0 20 * * *`, `Asia/Kolkata`). To satisfy:

- **One** daily schedule at **7:00 AM IST** (owned by Antigravity Cloud Automation, not GitHub Actions),
- **No** overlapping daily schedules, and
- **Preserved** CI validation (`scripts/validate_java.sh` + mock integration suite),

`.github/workflows/daily.yml` was kept strictly as a CI workflow triggered by `push`, `pull_request`, and manual `workflow_dispatch`.

---

## One-Time Setup on Antigravity Web (Remote Agents)

When your account is on an eligible plan (**Google AI Pro**, **Google AI Ultra**, or **Gemini Team / Workspace PAYG** with *Hosted remote agents* enabled):

1. Open [antigravity.google.com](https://antigravity.google.com) (or switch the Antigravity App composer runtime selector from **This Computer** to **Remote**).
2. Confirm you are in **Remote Conversations** (not **Remote Control** to your laptop).
3. Create a Remote Project attached to GitHub repository:
   `GNANA-TIRUPATI/gnana-daily-leetcode-autopilot`.
   - Remote Agents will automatically load:
     - `AGENTS.md` (repository instructions & safety guardrails)
     - `.agents/environment.json` (container Java/Python setup check)
4. Open **Automations** (or run `/automation` inside a Remote Agent chat) and configure **one** cloud automation using the exact specification in [`automation/cloud_automation_spec.json`](../automation/cloud_automation_spec.json):
   - **Name:** `GNANA Daily AutoSubmitter (7 AM IST)`
   - **Schedule:** `CRON_TZ=Asia/Kolkata 0 7 * * *` (daily at 7:00 AM IST)
   - **Execution Mode:** `DEVELOPMENT_MOCK_MODE` (until official LeetCode submission API is verified and approved)
   - **Model:** Flash (or Pro if deeper algorithm reasoning is desired)
   - **Laptop Dependency:** None
5. Do **not** add any real LeetCode passwords, cookies, or session tokens in **Environment variables** or **Network secrets** — real submission is blocked (`BLOCKED_UNSUPPORTED_SUBMISSION`).
6. Run a manual test via **Run Now** while your laptop is closed/disconnected (e.g., triggered from mobile browser), then inspect the recorded execution report and verify `execution_mode = DEVELOPMENT_MOCK_MODE` and `submission_source = MOCK_JUDGE`.

---

## Verification Checklist for Level 1

- [ ] Account eligibility for **Remote Agents** confirmed on `antigravity.google.com`.
- [ ] Remote Project connected to `GNANA-TIRUPATI/gnana-daily-leetcode-autopilot`.
- [ ] Single cloud automation created with `CRON_TZ=Asia/Kolkata 0 7 * * *` (no local sidecar duplicate).
- [ ] Cloud automation enabled by user (new automations start paused/disabled).
- [ ] One scheduled 7:00 AM IST execution observed with the laptop completely switched off.
