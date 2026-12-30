# MISSION: Pulse, a self-hosted status platform (home k3s + AWS EKS) with an AI incident digest

> **Status:** PLANNING  
> **Start date:** ____________  **Target finish:** ____________ (about 2.5 weeks, 12-14 working days)  
> **Repo:** `pulse-platform` (monorepo, see section 5)

---

## 1. Mission in one paragraph

Deploy an existing open-source status-monitoring app (**Uptime Kuma**) and build everything around it the way a real team would: containers, infrastructure as code, configuration management, GitOps delivery, a CI pipeline, and an **AI component** that turns raw alerts into short, readable incident digests. The app is the vehicle. The platform is the product.

The same Git repo deploys to **two environments**:
- **Home (production, on whenever the laptop is, nearly free):** a k3s cluster on a machine at home. It monitors real things I care about (internet connection, router, home services, my websites, SSL expiry, disk space) and sends AI digests to my phone every day. A public status page is served through a Cloudflare Tunnel, with no open ports.
- **AWS EKS (cloud, on demand):** created by Terraform, deployed by the same ArgoCD apps, used for learning cloud and for demos, then destroyed. AWS also hosts the cheap always-on parts: Terraform state, ECR, and nightly backups of the home data to S3.

---

## 2. Why this project (for the resume and interviews)

- It covers all seven areas in one system, and each area has a real reason to exist. Nothing is bolted on.
- It builds on what you already know (Linux, Helm, Argo) and fills the gaps (Terraform, cloud, Docker, Ansible, AI).
- It is demoable: a public URL, a `git push` that deploys itself, a Grafana dashboard, and an AI-written incident summary on your phone.
- It is a story you can tell: "I had to choose X over Y because Z, and this broke, and here is how I fixed it."
- It is **actually used**: it runs at home whenever the laptop is on and watches real services, so the incidents, numbers and stories are real ("running for X months, N services, Y real incidents digested").
- It has a **live link** a recruiter can click (the public status page), not only screenshots.
- It shows **portability**: one GitOps repo, the same Helm charts, two very different clusters (on-prem k3s and managed EKS).

---

## 3. Scope

| In scope | Out of scope (say this in interviews, it shows judgement) |
|---|---|
| Uptime Kuma as the monitored app (existing image, persistent storage) | Writing a new product app |
| `alert-digest`: a small Python service I write as glue (Alertmanager webhook to LLM to notification) | Multi-region, service mesh, Vault HA, custom CNI |
| Home k3s cluster as the home production environment (one machine) | HA home cluster, multiple home nodes |
| Real monitoring targets at home (see Phase 8) | Monitoring other people's systems |
| Ollama on the home machine (EC2 ai-host only as an optional cloud variant) | Production-grade SLOs, load testing |
| Cloudflare Tunnel (public status page) + Tailscale (private admin access) | Opening router ports, self-managed VPN server |
| AWS: VPC, EKS, ECR, S3 + DynamoDB for Terraform state, S3 bucket for home backups | Multiple AWS accounts, Control Tower |
| GitOps with ArgoCD (app-of-apps), managing the home cluster and EKS | Multi-cluster at scale, ApplicationSet generators across many clusters |
| Prometheus + Grafana (kube-prometheus-stack) | Full log pipeline (ELK/Loki stack tuning) |

**Optional simplification:** if you do not want to write any app code, skip `alert-digest`. Send Alertmanager straight to ntfy and do the AI part as a single documented experiment. You lose some interview value, so decide this in Phase 0.

---

## 4. Architecture

```
                         Developer
                             │  git push
                             ▼
              ┌──────────────────────────────┐
              │ GitHub Actions (CI)          │  lint → build → Trivy scan → push to ECR
              │                              │  → bump image tag in Git (PR or commit)
              └──────────────────────────────┘
                             │
                             ▼   Git = source of truth (one repo, per-env values)
        ┌────────────────────┴─────────────────────┐
        ▼                                          ▼
┌───────────────────────────────┐      ┌───────────────────────────────┐
│ HOME (production, laptop on)  │      │ AWS EKS (cloud, on demand)    │
│ k3s on one machine            │      │ Terraform: VPC, EKS, nodes    │
│ (Ansible: hardening, k3s,     │      │ created for demos/learning,   │
│  Ollama)                      │      │ destroyed after each session  │
│                               │      │                               │
│ ArgoCD (app-of-apps)          │      │ ArgoCD (same apps,            │
│  ├─ uptime-kuma (PVC)         │      │  values-aws.yaml)             │
│  ├─ kube-prometheus-stack     │      │  ├─ uptime-kuma (EBS PVC)     │
│  ├─ ingress-nginx             │      │  ├─ kube-prometheus-stack     │
│  ├─ ntfy                      │      │  ├─ ingress-nginx (ELB)       │
│  ├─ cloudflared ──► public    │      │  └─ alert-digest ──► Ollama   │
│  │   status page (no open     │      │      at home via Tailscale    │
│  │   ports)                   │      │      (or optional EC2 /       │
│  └─ alert-digest ──► Ollama   │      │       Claude API)             │
│        ▲         (local LLM)  │      └───────────────────────────────┘
│        │ Alertmanager webhook │
│        └── digest ──► ntfy ──►│──► my phone
│                               │
│ Monitors REAL targets:        │      ┌───────────────────────────────┐
│  internet/ISP, router, home   │      │ AWS always-on (cheap, <$2/mo) │
│  services, my websites, SSL   │─────►│  S3 + DynamoDB (TF state)     │
│  expiry, disk space           │backup│  ECR (images)                 │
└───────────────────────────────┘nightly│ S3 backup bucket (Kuma data) │
                                       └───────────────────────────────┘
```

---

## 5. Tech stack and why each piece is here

| Area | Tool | What it teaches you | Your starting point |
|---|---|---|---|
| Containers | Docker, Docker Compose | Multi-stage builds, image hygiene, local dev stack | Strong (Linux) |
| IaC | Terraform (+ `terraform-aws-modules`) | State, modules, plan/apply discipline, remote backends | Weak, main learning goal |
| Cloud | AWS (VPC, EKS, ECR, EC2, IAM, S3) | IAM roles, networking basics, managed K8s | Weak, main learning goal |
| On-prem K8s | k3s on a home machine | Bare-metal Kubernetes, local storage, running a real service | Medium |
| Secure access | Cloudflare Tunnel, Tailscale | Exposing a service with no open ports, zero-trust admin access | Low |
| Config mgmt | Ansible | Idempotent playbooks, roles, inventory, vault | Medium (Linux shell to automation) |
| Packaging | Helm | Charts, values per environment, dependencies | Strong |
| GitOps | ArgoCD | App-of-apps, sync waves, self-heal, drift | Strong |
| CI | GitHub Actions | Pipelines, OIDC to AWS (no long-lived keys), caching | Medium |
| Observability | Prometheus, Grafana, Alertmanager | ServiceMonitors, alert rules, dashboards | Medium |
| AI | Ollama (local LLM), optional Claude API | Calling an LLM from a service, prompt design, cost and latency trade-offs | Low |

**Repo layout (monorepo, ArgoCD watches it):**

```
pulse-platform/
├── app/alert-digest/        # small FastAPI service (Phase 7)
├── docker/                  # docker-compose.yml for local dev
├── terraform/
│   ├── bootstrap/           # S3 state bucket + DynamoDB lock + GitHub OIDC role
│   ├── network/             # VPC
│   ├── cluster/             # EKS + ECR
│   ├── backups/             # S3 bucket for home backups (lifecycle to Glacier) + scoped IAM
│   └── ai-host/             # optional: EC2 for Ollama (cloud variant)
├── ansible/
│   ├── inventory/           # home.yml (static) + aws_ec2.yml (dynamic)
│   ├── roles/hardening/
│   ├── roles/k3s/           # installs k3s on the home machine
│   ├── roles/ollama/
│   ├── roles/tailscale/
│   └── site.yml
├── charts/
│   ├── uptime-kuma/         # values.yaml + values-home.yaml + values-aws.yaml
│   └── alert-digest/
├── argocd/
│   ├── clusters/
│   │   ├── home/root-app.yaml   # app-of-apps for the home cluster
│   │   └── aws/root-app.yaml    # app-of-apps for EKS
│   └── apps/                # one Application per component (ntfy, cloudflared, backup job, ...)
├── .github/workflows/       # ci.yml, terraform.yml
└── docs/
    ├── architecture.md
    ├── runbook.md
    ├── decisions/           # ADRs: one short file per decision
    └── MISSION.md           # this file
```

---

## 6. The big steps (phases)

Order matters here because each phase depends on the one before it. The reasoning is in each phase's "Why now" line.

### Phase 0: Setup and decisions (0.5 day)
**Why now:** every later choice depends on these decisions.
- [x] Create a GitHub account structure: one public repo `pulse-platform`
- [x] Create an AWS account on the **free tier** (or use existing), MFA on root deferred by choice (see T07), create an admin IAM user for daily work (IAM Identity Center is not available on the free tier, see T02), set an **AWS Budget alert at $20/month**
- [x] Install locally: `docker`, `kubectl`, `helm`, `terraform`, `ansible`, `argocd` CLI, `aws` CLI, `kind` (for quick local tests)
- [x] Decide the open questions in section 11 and write the first 2-3 ADRs in `docs/decisions/`, including **"Why home k3s as production and EKS on demand, from one repo"**
- [x] Pick the home machine (old laptop, mini-PC, or main PC). Write down CPU, RAM, disk, and GPU
- [x] Choose the LLM model size that machine can run (CPU: 1-3B parameters; with a GPU: bigger)
- [x] Write the list of real things to monitor at home (start with 5-10, see Phase 8)

**Done when:** tools run, budget alert exists, home machine is chosen, decisions are written down.

### Phase 1: Docker (1 day)
**Why now:** images are the unit that Kubernetes, CI and ArgoCD all work with.
- [ ] Run Uptime Kuma with `docker run`, then with `docker-compose.yml` (volume for data)
- [ ] Write the `alert-digest` Dockerfile: multi-stage build, non-root user, pinned base image, `HEALTHCHECK`
- [ ] Add `.dockerignore`, check image size, run `hadolint` and `docker scout`/`trivy image` locally
- [ ] `docker-compose.yml` brings up: Uptime Kuma, alert-digest, Ollama, ntfy (for a full local loop)

**Done when:** `docker compose up` gives you a working local stack and a Kuma monitor sends a test alert through alert-digest to ntfy.

### Phase 2: Terraform and AWS (2 days, the biggest learning block)
**Why now:** you need a cluster and an ECR repo before you can deploy anything. Do the state bucket first, by hand-free bootstrap.
- [ ] `terraform/bootstrap`: S3 bucket for state (versioning on), DynamoDB table for locks, GitHub OIDC provider and role for CI
- [ ] `terraform/network`: VPC with public and private subnets across 2 AZs (use `terraform-aws-modules/vpc`)
- [ ] `terraform/cluster`: EKS (use `terraform-aws-modules/eks`), managed node group, ECR repos, IRSA or Pod Identity for one service
- [ ] `terraform/backups`: S3 bucket for home backups (versioning, lifecycle to Glacier after 30 days), plus an IAM identity that can only write to that bucket. This part stays up permanently
- [ ] Optional `terraform/ai-host`: one EC2 instance in a private subnet with SSM access (no SSH open to the internet). Skip it if EKS uses the home Ollama over Tailscale
- [ ] Use `terraform fmt`, `terraform validate`, `tflint`, and a `plan` output in each PR
- [ ] Tag every resource with `project=pulse` and `owner=me` (cost tracking)

**Done when:** `terraform apply` creates the whole cloud environment, `kubectl get nodes` works, and `terraform destroy` removes it cleanly while the state and backup buckets stay.

### Phase 3: Ansible (1.5 days)
**Why now:** the home machine (and the optional EC2) has no software on it yet. This is where Linux and config-management skills show.
- [ ] Inventory: static `home.yml` for the home machine, plus the `aws_ec2` dynamic plugin (tags, not IPs) if you use the EC2 ai-host
- [ ] Role `hardening`: unattended security updates, `ufw`, `fail2ban` if SSH is used, sysctl basics, a non-root deploy user
- [ ] Role `tailscale`: join the machine to your tailnet for private admin access (no ports open on the router)
- [ ] Role `k3s`: install k3s on the home machine, copy the kubeconfig to your laptop over Tailscale
- [ ] Role `ollama`: install Ollama as a systemd service, pull the chosen model, listen only on the LAN/Tailscale interface
- [ ] Reuse the same roles for home and EC2 through inventory groups (this shows role design)
- [ ] Use Ansible Vault for any secret, `ansible-lint` in CI
- [ ] Make it idempotent: running the playbook twice gives `changed=0` the second time

**Done when:** one command (`ansible-playbook site.yml`) turns the home machine into a working k3s node and LLM host, and a second run changes nothing.

### Phase 4: Helm (1.5 days)
**Why now:** Kubernetes needs manifests before ArgoCD can sync them. You already know Helm, so move faster here and spend time on values design.
- [ ] Use the community chart for `ingress-nginx` and `kube-prometheus-stack` (pin versions)
- [ ] Write your own chart `charts/uptime-kuma`: Deployment, Service, Ingress, PVC (EBS gp3), resource limits, probes
- [ ] Write `charts/alert-digest`: Deployment, Service, ConfigMap, Secret reference (not a plain secret), `ServiceMonitor`
- [ ] Use `values.yaml` plus `values-home.yaml` (k3s `local-path` storage, no cloud load balancer) and `values-aws.yaml` (EBS gp3, ELB). Make sure `helm lint` and `helm template | kubeconform` pass for both
- [ ] Add a `NetworkPolicy` so only the ingress and Alertmanager can reach alert-digest

**Done when:** `helm install` of both charts works on the home k3s cluster and on EKS, and gives a reachable Uptime Kuma URL on each.

### Phase 5: ArgoCD and GitOps (1.5 days)
**Why now:** this is the delivery layer. Everything before this was manual install. From here on, Git is the only way to change the cluster.
- [ ] Install ArgoCD with Helm (via Terraform or a bootstrap script, decide and write an ADR)
- [ ] Create `argocd/clusters/home/root-app.yaml` and `argocd/clusters/aws/root-app.yaml` (app-of-apps), with one `Application` per component pointing at the right values file
- [ ] Bootstrap the home cluster first. It is the one that stays. EKS gets the same bootstrap every time you rebuild it
- [ ] Turn on `automated` sync with `prune` and `selfHeal`. Test it by changing a replica count by hand and watching it revert
- [ ] Use sync waves so CRDs and the ingress controller come before apps
- [ ] Enable SSO or at least a strong admin password. ArgoCD UI is reachable only over Tailscale, never through the public tunnel

**Done when:** you change a value in Git, and both clusters update themselves with no `kubectl apply` or `helm install` from your laptop.

### Phase 6: CI pipeline (1.5 days)
**Why now:** with GitOps in place, CI only has to build, scan and propose a change.
- [ ] `ci.yml` on pull request: `hadolint`, `ruff`/`pytest` for alert-digest, `helm lint`, `kubeconform`, `ansible-lint`, `tflint`, `terraform validate`
- [ ] `ci.yml` on push to `main`: build image, Trivy scan (fail on HIGH/CRITICAL), push to ECR with the commit SHA as the tag
- [ ] Authenticate to AWS with **GitHub OIDC**, no access keys in secrets
- [ ] After a successful build, update the image tag in `charts/alert-digest/values.yaml` and commit (or open a PR). ArgoCD then deploys it
- [ ] `terraform.yml`: `plan` on PR (as a comment), `apply` only on manual approval (GitHub Environment with reviewers)

**Done when:** a code change in `app/alert-digest` goes from `git push` to a running new version in EKS with no manual steps, and a bad image (e.g., with a known CVE) is blocked by the scan.

### Phase 7: AI component: incident digest (1.5 days)
**Why now:** the platform is done, so the AI part is a real feature on top of it, not a demo that floats alone.
- [ ] Alertmanager sends a webhook to `alert-digest` when alerts fire or resolve
- [ ] `alert-digest` groups alerts (5-minute window), builds a prompt with alert name, labels, severity, and recent Uptime Kuma status, then calls **Ollama** (`/api/generate`) for a 3-5 line summary with "what is broken, likely cause, first check to do"
- [ ] Send the summary to **ntfy** (phone notification) and log it
- [ ] Add a fallback: if Ollama is down or slow (timeout 20s), send the raw alert text instead. The system must never silently drop alerts
- [ ] Evaluate it: write 10 sample alert sets, check summaries by hand, keep the prompt in a versioned file, record latency and quality notes in `docs/ai-evaluation.md`
- [ ] Optional: a switch to the Claude API for comparison (shows you know the trade-off between local and hosted models: cost, privacy, quality, latency)

**Done when:** you force a real failure (stop the Kuma container or scale a deployment to zero), and within a minute your phone shows a readable digest. The fallback path is tested too.

### Phase 8: Go live at home (1.5 days)
**Why now:** the platform and the AI digest work. Now point them at real things so the project is useful every day, not only in a demo.
- [ ] Add real Uptime Kuma monitors (start with 5-10):
  - Internet connection (ping 1.1.1.1 / 8.8.8.8) and DNS resolution
  - Home router admin page
  - Home services you run (Home Assistant, Pi-hole, NAS, Jellyfin, printer, cameras: whatever you have)
  - Your own websites or GitHub Pages, with **SSL certificate expiry** checks
  - The home machine itself: disk space and memory alerts from node-exporter
- [ ] Deploy **ntfy** in the home cluster (self-hosted) and install the ntfy app on your phone
- [ ] Deploy **cloudflared** (Cloudflare Tunnel) via ArgoCD and publish **only** the Uptime Kuma status page. This is the live link for the README and resume. Admin pages stay on Tailscale
- [ ] Add a nightly backup `CronJob` that copies Uptime Kuma data to the S3 backup bucket. **Test one restore** into EKS (this also proves the two environments are compatible)
- [ ] Add a "dead man's switch": an external free check (for example healthchecks.io) that alerts you if the home cluster itself stops sending heartbeats, because a dead cluster cannot alert about itself
- [ ] Start a simple incident log in `docs/incidents.md`: date, what broke, what the AI digest said, was it right. After 2 weeks, use these real alerts to re-check the prompt quality in `docs/ai-evaluation.md`

**Done when:** your internet or a home service goes down, your phone gets a correct AI digest, the public status page shows it, and last night's backup is in S3.

### Phase 9: Observability, docs and demo (1 day)
**Why now:** this is what a recruiter or interviewer actually sees.
- [ ] Grafana dashboard: Kuma uptime, pod restarts, alert-digest request count and latency, Ollama response time
- [ ] Alert rules: `KumaDown`, `PodCrashLooping`, `HighLatency` (keep it to 3-5, each with a runbook link)
- [ ] `docs/architecture.md` with the diagram, `docs/runbook.md` (how to deploy, roll back, destroy, rotate the model), and 3-5 ADRs
- [ ] Record a 2-minute demo (screen recording or GIF): push a change, watch ArgoCD sync on both clusters, cause a failure, receive the AI digest
- [ ] Write the README: problem, architecture, link to the live status page, how to run, cost estimate (home vs. AWS), real usage numbers, what I would do next

**Done when:** a stranger can read the README and understand the project in 5 minutes.

### Buffer (1 day)
Use this for whatever broke. Something always does: IAM permissions, EKS version upgrades, DNS, ArgoCD sync loops. Note every bug in the Progress log below. Each one is an interview story.

---

## 7. Budget and safety rules

- **Cost:** EKS control plane is about $0.10/hour, plus nodes, NAT gateway and EC2. Left running for a month it can cost $150-250. Rule: **run `terraform destroy` on the EKS environment at the end of every work session** and rebuild next time (this is also a good practice to show). The home cluster is never destroyed (cost: electricity only). The always-on AWS parts (state bucket, DynamoDB lock, ECR, backup bucket) should stay under ~$2/month. Put both estimates in the README.
- **Exposure:** only the Uptime Kuma status page is public (through Cloudflare Tunnel). ArgoCD, Grafana, Kuma admin, Ollama and SSH are reachable only over Tailscale. No ports are forwarded on the home router.
- **Secrets:** never commit keys or tokens. CI uses OIDC. Local secrets go in `.env` (git-ignored) or Ansible Vault. Run `gitleaks` in CI.
- **Least privilege:** the GitHub OIDC role and the EKS node role get only the permissions they need. Write this down, it is a strong interview topic.
- **Backups:** Uptime Kuma data from the home cluster is backed up nightly to S3. A backup only counts once a restore has been tested.

---

## 8. Definition of Done (whole project)

- [ ] `git push` deploys a new version to the home cluster and to EKS with no manual commands (CI and ArgoCD)
- [ ] AWS infrastructure is created and destroyed by Terraform, with remote state and locking
- [ ] The home machine (and the optional EC2) is configured only by Ansible, and the playbook is idempotent
- [ ] All workloads are Helm charts with per-environment values (`home` and `aws`)
- [ ] The home cluster runs whenever the laptop is on and monitors at least 5 real targets (upgrade: a mini-PC that stays on, see ADR-0001)
- [ ] The public status page is live and linked from the README. No admin page is public
- [ ] Nightly backups go to S3, and one restore has been tested
- [ ] Secrets are not in Git, and CI uses OIDC (no long-lived AWS keys)
- [ ] Failure leads to an AI-written digest on the phone, and the fallback is tested
- [ ] Dashboards and at least 3 alert rules exist
- [ ] README, architecture diagram, runbook, and ADRs are written
- [ ] Demo recording is made and linked from the README

---

## 9. Resume bullets (draft, fill in the real numbers)

- Designed and built a GitOps platform deployed from one repo to two environments, an on-prem k3s cluster and an on-demand AWS EKS cluster (Terraform-managed VPC, cluster and ECR); ArgoCD app-of-apps delivering Helm charts with per-environment values; deploys in under `___` minutes from merge with no manual steps.
- Ran the platform at home on a laptop VM for `___` months, monitoring `___` real services with a public status page (Cloudflare Tunnel, zero open ports) and S3 backups with tested restores.
- Built a CI/CD pipeline in GitHub Actions with OIDC authentication to AWS (no stored keys), image scanning with Trivy (blocking HIGH/CRITICAL), and policy checks (hadolint, kubeconform, tflint).
- Automated bare-metal provisioning with idempotent Ansible roles (hardening, Tailscale, k3s, Ollama as a systemd service), reused across on-prem and cloud hosts.
- Added an LLM-based incident summarizer that turns Alertmanager alerts into phone notifications, with a tested fallback; digested `___` real incidents, with `___`% judged correct in the incident log.

---

## 10. Interview prep (answer these before you apply)

Prepare a 60-90 second answer for each. Use the form: *"I chose X over Y because Z. The trade-off was W. Here is what broke."*

- Why Terraform state in S3 with a DynamoDB lock? What happens if two people apply at once?
- How does ArgoCD know a change happened, and what does `selfHeal` do?
- Why OIDC for GitHub Actions instead of access keys?
- Why Ollama on the host and not inside the cluster? (CPU, memory, isolation, cost. Be honest about the trade-off.)
- Why run production at home and EKS only on demand? What is different between k3s and EKS (storage, load balancers, IAM), and how did your Helm values handle it?
- How do you expose a home service safely? (Cloudflare Tunnel vs. port forwarding, Tailscale for admin access.)
- Who monitors the monitor? (Dead man's switch, external heartbeat.)
- Tell me about a real incident the system caught. (Use `docs/incidents.md`.)
- How did you keep Ansible idempotent? Show one task that is not.
- What would you change for production? (Multi-AZ node groups, separate AWS accounts, Vault or External Secrets, WAF, backups tested by restore.)
- What do you do when an LLM is down or wrong? (Fallback, timeouts, prompt evaluation.)

---

## 11. Open questions for me (decide in Phase 0)

- [x] Which home machine runs production? A Hyper-V VM on the laptop (ADR-0001, `docs/home-server.md`).
- [x] Keep `alert-digest` or skip it? Keep it (ADR-0003).
- [x] Which model? `qwen3.5:2b-q4_K_M` (`docs/ai-evaluation.md`). EKS uses the home Ollama over Tailscale.
- [x] Local or hosted LLM for the main path? Local, with the Claude API as an optional switch (ADR-0003).
- [x] One repo or two? Monorepo (ADR-0002).
- [ ] (Deferred to Phase 8) Domain name: Cloudflare Tunnel needs a domain on Cloudflare (about $10/year). Buy one, or use a free option?
- [x] Which 5-10 real targets do I monitor first? See `docs/monitor-targets.md`.

---

## 12. My planning space (write here, this part is yours)

### 12.1 My approach in my own words
> Write how you want to do this, in your own way. What you want to get out of it, what you already know, and what scares you.
i know how to work with docker helm k8s and argo. its hard for me that i do not know how to build this in my mind. i do not know how to write the alert-digest and what it should be. 


### 12.2 Decisions log

| Date | Decision | Why | Alternatives I rejected |
|---|---|---|---|
| 2026-12-24 | Home VM on the laptop plus EKS on demand, one repo (ADR-0001) | No always-on machine, and EKS left on breaks the budget | Cloud VPS, mini-PC now, WSL2, k3d, EKS always on |
| 2026-12-24 | Monorepo (ADR-0002) | One developer, one place to read and change | Separate app and GitOps repos |
| 2026-12-24 | Keep alert-digest; Ollama `qwen3.5:2b-q4_K_M` by default, Claude API as an optional switch (ADR-0003) | Private, no per-call cost, measured under the 20s timeout | Skip it, `llama3.2:3b`, `qwen2.5:7b`, EC2 Ollama, Claude by default |
| 2026-12-24 | EKS uses the home Ollama over Tailscale (ADR-0003) | Free; raw alerts are sent when the laptop is off | EC2 ai-host, Claude API |
| 2026-12-22 | IAM user with one access key (ADR-0004) | Identity Center is not available on the free tier | Identity Center, `aws login`, root |
| 2026-12-24 | Domain: decide in Phase 8 | Not needed before then | Buying one now |

### 12.3 Things I want to learn deeply (and why)

- 
- 
- 

### 12.4 Things I am worried about

- 
- 

### 12.5 Daily log

| Day | Planned | Done | Blockers / bugs (= interview stories) |
|---|---|---|---|
| 1 |  |  |  |
| 2 |  |  |  |
| 3 |  |  |  |
| 4 |  |  |  |
| 5 |  |  |  |
| 6 |  |  |  |
| 7 |  |  |  |
| 8 |  |  |  |
| 9 |  |  |  |
| 10 |  |  |  |
| 11 |  |  |  |
| 12 |  |  |  |
| 13 |  |  |  |
| 14 |  |  |  |

### 12.6 Ideas for later (not in this mission)

- 
- 

### 12.7 Interview answers I want to rehearse

- Question:  
  My answer (draft):  

---

## 13. How to use this file

1. Fill section 11 before you start, because it sets the shape of everything after.
2. Work through the phases in order. Tick boxes as you go.
3. When something breaks, write it in the daily log the same day. Good stories come from real problems.
4. At the end of the mission, move the file to `docs/MISSION.md` in the repo, or save it to your notes vault, and keep section 12 as your personal record.
