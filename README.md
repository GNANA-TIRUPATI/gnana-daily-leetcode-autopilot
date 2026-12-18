# GNANA Daily LeetCode Autopilot

A cloud-hosted Java workspace for the LeetCode Daily Challenge.

## What this repository currently automates

- Runs in GitHub Actions every day at **8:00 PM India Standard Time (IST)**.
- Compiles and runs standalone Java solution files committed in `solutions/`.
- Uploads a validation report as a GitHub Actions artifact.
- Runs on GitHub-hosted infrastructure, so your laptop does not need to be on.

## Important limitation: LeetCode access and submission

This repository does **not** fetch LeetCode problem statements or submit solutions to your account. LeetCode's current Terms of Service prohibit crawling/scraping and processes that operate while you are not logged into the platform. No official supported submission interface for this unattended workflow has been verified.

Do not add LeetCode session cookies, passwords, or browser tokens to source files. Do not use unofficial private endpoints or bypass platform protections. The safe supported workflow here is to prepare and test Java code locally/in CI, then submit it yourself through the official LeetCode interface.

## Repository structure

```
.github/workflows/daily.yml   # 8 PM IST cloud schedule
solutions/                    # Standalone Java solutions
reports/                      # Generated run reports (workflow artifact)
scripts/                      # Validation scripts
```

## Add a solution

1. Create `solutions/<ClassName>.java`.
2. Use a standalone public class whose name matches the filename, with a `main` method containing sample assertions or tests.
3. Push to the default branch.
4. The scheduled workflow compiles and runs available files and uploads a report.

LeetCode's usual `class Solution` submission format often has no `main` method and may not compile standalone. Wrap it in a problem-specific test harness before placing it in this CI validation folder.

## Schedule

The workflow uses GitHub Actions' timezone-aware schedule:

- Cron: `0 20 * * *`
- Timezone: `Asia/Kolkata`

GitHub may delay scheduled workflow starts during periods of high Actions load. GitHub Actions must remain enabled for this repository. The workflow runs from the default branch.

## Current status

- [x] GitHub repository created
- [x] Daily 8 PM IST cloud Java-validation workflow committed
- [x] Validation report artifact configured
- [ ] Automated AI challenge solving
- [ ] Official supported LeetCode submission mechanism

The final two items are not implemented. This workflow is a Java runner and validator, not an autonomous AI model or LeetCode submitter.
