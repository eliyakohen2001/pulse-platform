# ADR-0003: Keep alert-digest, with a local LLM by default

- **Date:** 2026-12-24
- **Status:** Accepted
- **Related:** T05, T07, MISSION.md §6 (Phase 7), `docs/ai-evaluation.md`

## Context
Raw alerts are hard to read on a phone. A small service can group them and ask an LLM what is broken, the likely cause and the first check. The home machine has no NVIDIA GPU, so local models run on CPU. A digest that arrives late or wrong is worse than none.

## Decision
- Keep `alert-digest` and write it myself.
- Default model: **Ollama `qwen3.5:2b-q4_K_M`** (thinking off, temperature 0).
- **Timeout 20s.** On timeout or error, send the raw alert. No alert is silently dropped.
- **EKS** uses the home Ollama over Tailscale.
- **Claude API** stays as an optional switch, added in Phase 7 for comparison.

## Consequences
**Good**
- No per-call cost, and alert text stays on my own machines by default.
- A measured choice: about 9s cold in the strict-prompt test.
- The switch gives a real local-versus-hosted comparison.

**Bad (accepted)**
- A 2B model makes mistakes, including invented details. The digest is a hint, and no suggested command is run automatically.
- Speed varies with the laptop's load. One slower session measured up to 17.5s, close to the timeout.
- EKS gets digests only while the laptop is awake, and raw alerts otherwise.

## Alternatives considered
- **Skip alert-digest:** loses the part of the project I most need to learn.
- **`llama3.2:3b`:** stated cause and effect backwards in the test.
- **`qwen2.5:7b`:** better answers, but too slow for the timeout.
- **EC2 running Ollama:** costs money.
- **Claude API as the default:** costs per call, and alert text leaves my network.

## Upgrade path
Write a superseding ADR if digests often time out or are judged wrong in the incident log, or if the home hardware changes. The options then are a larger local model on better hardware, or the Claude API as default.
