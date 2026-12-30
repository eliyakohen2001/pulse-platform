# ADR-0002: One monorepo, not separate app and GitOps repos

- **Date:** 2026-12-24
- **Status:** Accepted
- **Related:** T07, MISSION.md §5

## Context
The project holds application code, Helm charts, ArgoCD definitions, Terraform and Ansible. A common GitOps setup splits app code from deployment config. There is one developer.

## Decision
Keep everything in `pulse-platform`. CI builds the image, pushes it to ECR, then commits the new image tag to the same repo.

## Consequences
**Good**
- One place to read, and one pull request can change code and deployment together.
- Simpler for a reader who wants to understand the project quickly.

**Bad (accepted)**
- CI commits back to the repo it builds from. It needs path filters, so that a tag bump does not start another build.
- No separate permissions for app code and deployment config.
- The history mixes feature commits with automated tag bumps.

## Alternatives considered
- **`pulse-platform` plus `pulse-gitops`:** cleaner separation and permissions, but two repos and cross-repo CI credentials for one person.

## Upgrade path
If more people join, or deployment needs its own access control, move `argocd/` and the charts to a second repo and point the root apps at it.
