# AGENTS.md — GNANA Autonomous LeetCode AutoSubmitter

Instructions loaded automatically by Antigravity agents (including Remote Agents).

## Non-Negotiable Policy & Security Guardrails

1. **Feasibility Status:** `BLOCKED_UNSUPPORTED_SUBMISSION` (see `docs/FEASIBILITY_REPORT.md`).
2. **Default Mode:** Always run in `DEVELOPMENT_MOCK_MODE` using `MOCK_JUDGE`. Never automatically switch to `AUTHORIZED_REAL_MODE`.
3. **Prohibited Actions:**
   - Do NOT scrape or crawl `leetcode.com`.
   - Do NOT call undocumented internal endpoints (e.g., `leetcode.com/graphql` or `/problems/*/submit/`).
   - Do NOT request, store, log, or commit real LeetCode passwords, `LEETCODE_SESSION`, `csrftoken`, or API tokens.
   - Do NOT solve or bypass Cloudflare/CAPTCHA or anti-bot protections.
   - Do NOT label `MOCK_JUDGE` results as real `ACCEPTED` verdicts — always use `MOCK_*` prefixes and keep histories strictly separated (`state/history/mock/` vs `state/history/real/`).
4. **Timezone:** Always resolve calendar dates in `Asia/Kolkata` (`YYYY-MM-DD`). Reject stale or future challenges (`CHALLENGE_VERIFICATION_FAILED`).
5. **Cloud Execution Boundary:** Do NOT install local-only `~/.gemini/config/sidecars/` schedules and claim they run with the laptop switched off. The single daily schedule (`CRON_TZ=Asia/Kolkata 0 7 * * *`) belongs in Google-managed Antigravity Remote Agents (`automation/cloud_automation_spec.json`).

## Common Commands

```bash
# Check submission feasibility outcome
python3 -m gnana_autosubmitter feasibility

# Execute full 12-step mock pipeline
python3 -m gnana_autosubmitter run --mode DEVELOPMENT_MOCK_MODE

# Run full mock integration test suite
python3 -m pytest -v

# Run preserved standalone Java solution validator
bash scripts/validate_java.sh
```
