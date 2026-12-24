# ADR-0004: AWS access key for daily work (free tier, no Identity Center)

- **Date:** 2026-12-22
- **Status:** Accepted, with a revisit before Phase 2 (paid resources)
- **Related:** T02 (AWS account), T07 (decisions), MISSION.md §5, §7

## Context
The mission asks for an admin IAM Identity Center user, so daily work never uses root and no long-lived keys sit on the laptop. IAM Identity Center is not available on the AWS free tier, and the local AWS CLI (2.28.8) has no `aws login`, which would give short-lived credentials without Identity Center. The account is on the free tier and has a $20/month budget alert.

## Decision
Use an IAM user `pulse-admin` with `AdministratorAccess` and **one access key**, stored only in a named CLI profile (`~/.aws/credentials`, `--profile pulse-admin`) on each machine (Windows and WSL). Root is used only for billing and emergencies. CI does not use keys: GitHub Actions authenticates with OIDC.

## Consequences
**Good**
- Works on the free tier today, with no paid plan.
- Named profile: Terraform and Ansible pick the identity explicitly.
- Root stays out of daily work; CI has no stored AWS keys.

**Bad (accepted)**
- The key is long-lived, which goes against the "no long-lived keys" goal. Anyone with the file can act as admin until it is rotated or deleted.
- `AdministratorAccess` is broader than least privilege. The least-privilege work is in the CI and EKS roles, not here.

**Mitigations**
- The key is never committed (`~/.aws/credentials` is outside the repo; `.env*` and secret patterns are in `.gitignore`).
- Rotate every 90 days; record the creation date in T02's log.
- If the laptop is lost or the key leaks: deactivate the key in IAM first, then delete it.
- Budget alert at $20/month, and a cost check before each Phase 2 session.

## Alternatives considered
- **IAM Identity Center + `aws sso login`:** the ideal (short-lived credentials). Rejected for now: not available on the free tier.
- **`aws login` (CLI browser login):** short-lived, no Identity Center. Rejected for now: not in the local CLI 2.28.8. Upgrade path, once the CLI supports it.
- **Root account with MFA:** rejected: the root user should not do daily work.

## Upgrade path
When the CLI supports `aws login`, or the account can use Identity Center:
1. Switch the `pulse-admin` profile to the new login method.
2. Delete the access key in IAM.
3. Write a new ADR that supersedes this one.
