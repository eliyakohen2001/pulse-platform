# AI evaluation

## Phase 0: model benchmark (2026-12-24)

**Choice: `qwen3.5:2b-q4_K_M`**, with `think=false`, `temperature=0` and `num_predict=150`.
It was the fastest of the three with the strict prompt, it got the direction of cause and effect right, and it suggested only read-only commands in those runs.

**Fallback: the raw alert text**, not a second model (see below).

### Setup
- Ollama 0.40.25, CPU only, VM with 4 vCPU and 12 GB (host i5-1335U).
- Timings come from the `/api/generate` response. The target is under the 20s alert-digest timeout.
- Sample A: disk at 3% free on `/`, plus `uptime-kuma-0` crash-looping with `SQLITE_FULL`. The right answer is that the full disk causes the crash.
- Sample B: memory at 96%, plus `prometheus-0` crash-looping after `OOMKilled`.

### Total time per digest

| Round | `llama3.2:3b` | `qwen3.5:2b-q4_K_M` | `qwen2.5:7b` |
|---|---|---|---|
| 1. Loose prompt, default sampling, cold (3 runs) | 22.1-30.6s | 15.8-17.5s | 21.5-26.1s |
| 2. Strict prompt, temperature 0, cold (3 runs) | 11.9-13.2s | 8.6-9.1s | 20.5-20.9s |
| 3. Same as 2, model already loaded (3 runs) | 8.5-9.9s | 6.8-7.1s | 17.0-19.6s |
| 4. Sample B, model loaded (1 run) | 7.0s | 7.4s | 19.9s |
| Output speed, rounds 2-4 | 11-12 tok/s | 16-19 tok/s | 4.6-5.9 tok/s |
| Memory while loaded | 2.6 GB | 1.6 GB | 5.1 GB |

Round 1 ran in an earlier session, where both small models generated at a little over half the speed seen later. The cause was not found, so do not credit the whole round 1 to 2 improvement to the new prompt. It does show that speed on this laptop varies.

### Quality

| Model | Result |
|---|---|
| `llama3.2:3b` | **Rejected.** With the strict prompt it says the pod crash causes the full disk, which is backwards. Round 1 missed the pod entirely. |
| `qwen3.5:2b-q4_K_M` | **Chosen.** Cause correct on sample A in rounds 2 and 3. Weak points: one warm run added "database corruption", which no alert says; on sample B it put the lines in the wrong order, gave a vague BROKEN line and a CHECK that does not confirm the cause. In round 1 it once invented a command (`kubeadm jettison`). |
| `qwen2.5:7b` | Accurate and brief, the best on sample B, but at or above the 20s limit when cold. |

### Why there is no fallback model
The 7B is too slow for the timeout, and `llama3.2:3b` states the wrong cause. A wrong digest is worse than the raw alert, so if the chosen model fails or times out, send the raw alert.

### Limits of this test
- Two sample alerts. This is enough to choose a starting model, not to trust it.
- The laptop's load and power state were not controlled.
- Phase 7 should add more alert samples and check the output format in code.

### Prompt used in rounds 2-4

```text
You are an on-call assistant. Write a phone notification for the alerts below.
Reply with exactly 3 lines and nothing else:
BROKEN: <every affected thing, from all alerts>
CAUSE: <the single root cause; if one alert explains another, say "X causes Y">
CHECK: <one read-only command that confirms the cause>
Rules: use only facts from the alerts. Never suggest a command that deletes, restarts or changes anything.

<Alertmanager JSON>
```

The prompt's rules are not a safety guarantee. alert-digest must never run a suggested command.
