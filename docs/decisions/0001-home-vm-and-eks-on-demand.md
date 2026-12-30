# ADR-0001: Home VM on a laptop plus EKS on demand, from one repo

- **Date:** 2026-12-24
- **Status:** Accepted
- **Related:** T04, T07, MISSION.md §4, §7, `docs/home-server.md`

## Context
The project needs a "production" environment that costs little, and an AWS environment to practise on. There is no machine at home that stays on. The only hardware is a Windows 11 laptop (i5-1335U, 32 GB, no NVIDIA GPU) that is awake about 2 hours a day and sleeps otherwise. EKS left running costs far more than the $20/month budget.

## Decision
- **Home (production):** an Ubuntu 24.04 VM on Hyper-V (4 vCPU, 12 GB), running k3s. It is up only while the laptop is awake.
- **AWS (on demand):** EKS created by Terraform for a session, then destroyed.
- **One repo** drives both through ArgoCD, with per-environment Helm values.
- **Ansible control node:** WSL Ubuntu-24.04, because Ansible does not run on Windows.

## Consequences
**Good**
- No new hardware and no always-on cloud bill.
- The VM behaves like a real server (SSH, systemd, fixed IP), so the Ansible roles carry over to other hosts.
- The same charts run on k3s and EKS, which shows the differences between them.

**Bad (accepted)**
- The home side is off about 22 hours a day. The public status page is down then, and outages in that time are not observed.
- A nightly job does not run while the laptop sleeps. Backups must run when the machine wakes, or at a time it is usually awake.
- The dead man's switch needs a grace period longer than a day, so it is slow to report a real failure.
- Uptime figures describe only the hours the laptop was awake, and must be presented that way.
- WSL and the VM are on separate virtual networks, so a logon task must enable forwarding.

## Alternatives considered
- **WSL2 as the server:** awkward to harden and to network.
- **k3d:** no host for Ansible to manage.
- **Always-on cloud VPS:** a monthly cost, and it removes the on-prem part.
- **Buying a mini-PC now:** not spending money before the platform works.
- **EKS always on:** breaks the budget.

## Upgrade path
Move home production to a mini-PC that stays on. Run the same Ansible roles against it, let ArgoCD sync, restore the backup, and write an ADR that supersedes this one.
