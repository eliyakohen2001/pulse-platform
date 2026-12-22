# Monitor targets

The list of real things the home monitor (Uptime Kuma, plus Prometheus for host metrics) will watch in Phase 8. Each target has a check type, an interval, and the condition that counts as "down". The last column says when the target becomes real, so it is clear what exists today: nothing in this list is live yet.

## Targets

| # | Name | Type | Target | Interval | Down when | Live when |
|---|---|---|---|---|---|---|
| 1 | Internet, Cloudflare DNS | Ping | `1.1.1.1` | 60 s | 3 failed pings in a row (about 3 min) | Phase 8 |
| 2 | Internet, Google DNS | Ping | `8.8.8.8` | 60 s | 3 failed pings in a row (about 3 min) | Phase 8 |
| 3 | DNS resolution | DNS | `google.com` resolved by `<router-ip>` (router / ISP DNS) | 60 s | Query times out, returns an error, or returns no A record | Phase 8 |
| 4 | Home router admin page | HTTP | `http://<router-ip>/` | 60 s | Timeout, connection refused, or HTTP status 5xx (3 failures in a row) | Phase 8 |
| 5 | Home VM disk space | Prometheus | node-exporter `node_filesystem_avail_bytes` on `/` | 1 min (rule evaluates every 1 min) | Free space under 15% for 10 min | Metric: Phase 4. Alert: Phase 8 |
| 6 | Home VM memory | Prometheus | node-exporter `node_memory_MemAvailable_bytes` | 1 min (rule evaluates every 1 min) | Available memory under 10% for 5 min | Metric: Phase 4. Alert: Phase 8 |
| 7 | GitHub status page | HTTP | `https://www.githubstatus.com` | 5 min | Timeout or HTTP status other than 200 (2 failures in a row) | Phase 8 |
| 8 | Repo page, HTTP and SSL expiry | HTTP (+ SSL expiry) | `https://github.com/eliyakohen2001/pulse-platform` | HTTP 5 min, SSL check 1 h | HTTP not 200, or the certificate expires in under 14 days | Phase 8 |
| 9 | Platform: ntfy | HTTP | `http://<ntfy-host>/v1/health` (cluster-internal or over Tailscale) | 1 min | Non-200 or timeout | Planned. Active after Phase 8 (ntfy is deployed in Phase 8) |
| 10 | Platform: ArgoCD | HTTP | `https://<argocd-host>/healthz` (reachable only over Tailscale) | 1 min | Non-200 or timeout | Planned. Active after Phase 5 |
| 11 | Platform: Grafana | HTTP | `http://<grafana-host>/api/health` | 1 min | Non-200 or timeout | Planned. Active after Phase 4 (kube-prometheus-stack) |

Targets 1-8 are the real home targets from the design session (1-4 confirmed, 5-8 extras). Targets 9-11 are the platform watching itself. They do not exist yet.

## Notes

**The laptop is not always on.** The home monitor runs on the home VM, which stays on 24/7. Your laptop does not need to be on for the monitor to work. But "internet down" (targets 1-3) only means something while the home VM is running. If the VM is off, pings fail for a reason that is not the internet. Likewise, the EKS cluster is created and destroyed on demand, so no home target should depend on it. Targets 1-8 must only run from the home cluster.

**Placeholders to fill in (do not guess them):**
- `<router-ip>`: the router's LAN address. Find it in Phase 3 or Phase 8 (for example from the router's own status page or `ip route` on the VM). Use the same value for targets 3 and 4.
- `<ntfy-host>`, `<argocd-host>`, `<grafana-host>`: the in-cluster Service names or Tailscale hostnames, set when those apps are deployed (Phases 4, 5, 8). Not known yet.
- No personal domain is used. Target 8 is a concrete example on GitHub. Replace it with your own website once you have a domain (see MISSION.md section 11).

**What each "down" condition means:**
- **Ping (1, 2):** No ICMP reply from a public resolver. It usually means the ISP link is down or badly degraded. Three failures in a row avoids alerts on a single lost packet. The two targets are independent, so if only one fails, the problem is probably that resolver or the route to it, not the whole line.
- **DNS (3):** The resolver used by the home network did not answer correctly. Internet ping can still work (target 1-2 OK) while DNS is broken, so this check catches a failure the pings miss.
- **Router HTTP (4):** The router admin page does not answer. This can mean the router is rebooting, its admin UI has crashed, or the LAN is broken. It does not by itself mean the internet is down.
- **Disk (5):** The root filesystem is nearly full. A full disk stops k3s, the local-path PVCs and the Prometheus TSDB, so this is an early warning.
- **Memory (6):** Little memory is available. A sustained low value leads to OOM kills on the VM. The 5-minute window ignores short spikes such as a single build.
- **GitHub status (7):** GitHub's own status page is unreachable or unhealthy. This is an external dependency, not our fault. Use it to answer "is it me or GitHub?" when CI or ArgoCD sync stops.
- **Repo page and SSL (8):** The page does not load, or the certificate is close to expiry. The SSL part teaches the pattern. GitHub manages its own certificates, so this check will not fire in practice. The same check on your own domain (once you have one) is the one that matters.
- **Platform endpoints (9-11):** The app is not answering its health endpoint. Targets 9 and 11 are the monitor watching the platform. Target 9 (ntfy) matters because ntfy is how alerts reach the phone. If ntfy is down, the monitor cannot tell you so. The dead man's switch (Phase 8) covers that case, so do not rely on target 9 alone.

## Decisions to review

These are choices I made without asking. Change any of them.

1. **11 rows, of which 8 are real home targets.** The mission asks for 5 to 10. I kept the platform endpoints as planned rows so the list shows the full picture, and they are clearly marked "not live yet".
2. **Ping and DNS checks run every 60 s, with 3 failures in a row before "down".** Shorter intervals mean faster alerts but more false alarms from single packet losses.
3. **Router HTTP check uses `http://` on the LAN.** Many routers serve admin pages over HTTP only. If yours uses HTTPS with a self-signed certificate, the check needs "ignore TLS errors" set.
4. **Disk threshold 15% free, memory threshold 10% available.** Both are common defaults. Disk is more lenient because a full disk is the bigger problem.
5. **GitHub status is an HTTP check (not keyword).** The status page's exact wording may change, so a plain 200 check is more stable. Switch to a keyword check if you want to catch partial outages.
6. **Repo page is the SSL example.** It is a real page you own, but GitHub controls its certificate, so the SSL alert will never fire. It shows the pattern. Replace it with your own domain when you have one.
7. **Platform endpoints (ArgoCD, Grafana, ntfy) are included as planned targets.** ArgoCD is reachable only over Tailscale (MISSION.md section 7), so the monitor must be able to reach it over the tailnet. Decide how in Phase 8. Grafana comes with kube-prometheus-stack (Phase 4) and ntfy is deployed in Phase 8. Phase 9 alert rules (`KumaDown`, `PodCrashLooping`, `HighLatency`) are separate from these HTTP checks and are not listed here.
8. **Intervals of 5 min (GitHub) and 1 h (SSL).** Low-change checks do not need frequent polling.
