# GNANA Daily LeetCode Autopilot

A cloud-hosted Java workspace for the LeetCode Daily Challenge.

## What this repository currently automates

- Runs in GitHub Actions every day at **8:00 PM India Standard Time (IST)**.
- Creates a dated run report and validates any Java solution committed in `solutions/`.
- Compiles and runs local Java tests using the JDK.
- Keeps the laptop out of the execution loop: scheduled jobs run on GitHub-hosted runners.

## Important limitation: LeetCode submission

This project does **not** claim to submit solutions to LeetCode automatically. No supported, authenticated submission interface has been configured or verified. GitHub Actions can run code in the cloud, but it cannot submit to your LeetCode account merely by running tests.

Do not add LeetCode session cookies, passwords, or browser tokens to source files. Do not use unofficial private endpoints or bypass platform protections. Until LeetCode offers or documents a permitted submission mechanism for this use, submit the verified Java solution manually on the official site.

## Repository structure

```
.github/workflows/daily.yml   # 8 PM IST cloud schedule
solutions/                    # One Java solution per problem
tests/                        # Optional test input / notes
reports/                      # Generated run reports (workflow artifact)
scripts/                      # Validation scripts
```

## Add a solution

1. Create `solutions/<ProblemName>.java`.
2. Include a standalone class with a `main` method for local test execution, or adapt the validator for your preferred format.
3. Push to the default branch.
4. The scheduled workflow compiles and runs available solution files and uploads a report.

For LeetCode's usual `class Solution` format, use the problem-specific harness supplied in the file or copy the method into LeetCode's editor for final submission.

## Schedule

The workflow cron expression is `30 14 * * *` (UTC), equivalent to 20:00 IST (UTC+5:30). GitHub scheduled workflows may start later than the exact minute due to platform load. GitHub Actions must remain enabled for this repository.

## Current status

- [x] GitHub repository created
- [x] Cloud schedule and Java validation scaffold
- [ ] Official daily-challenge source integration
- [ ] A verified, permitted LeetCode submission mechanism

The last two items are intentionally not represented as complete. The scheduled workflow is a runner and validator, not an autonomous AI model or LeetCode submitter.
