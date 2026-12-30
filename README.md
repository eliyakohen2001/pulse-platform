# pulse-platform

pulse-platform is a monorepo for a small platform project that runs on two targets: a home server (k3s in a VM on a laptop, up while the laptop is on) as the production environment, and AWS (EKS, created on demand) for cloud infrastructure, with both managed from this one repo through GitOps (ArgoCD). It covers the parts a platform engineer deals with day to day: containers, Terraform, Ansible, Helm charts, CI/CD, secrets handling, backups and monitoring. The full scope, phases and decisions are in [MISSION.md](MISSION.md).

**Work in progress.** The repository layout is in place, but most components are still being built. Expect folders to be empty and docs to change.
