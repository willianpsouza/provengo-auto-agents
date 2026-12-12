# Autonomy Feasibility Analysis — ProvengoAutoAgents

Date: 2026-12-12. Pre-flight before unattended build.

## Verdict: FULL autonomy for approved scope (local vertical slice + Demo 1)

Blockers resolved by decision below. No host installs, no API keys needed.
Remaining out-of-scope (follow-up): full dashboard, Demo 2, full §32 checklist.

## DECISIONS (2026-12-12, user-approved)
1. **No host Python/uv/brew.** Whole app runs containerized (Python 3.12 image) +
   Postgres container. Deviation from §6 "native dev" — documented as ADR-0001.
2. **Ollama stays native on host.** App reaches it via `host.docker.internal:11434`
   (verified reachable from container, exit=0). Preserves Apple Silicon accel (§24).
3. **Providers:** codex + claude subscription CLIs as agent-runtimes. External raw
   APIs unset → adapters built, marked unvalidated. Gemini absent → documented unsupported.
   Container→host CLI exec constraint: agent-runtime adapters run host-side; deferred,
   local Llama is primary for Demo 1.
4. **Scope:** local-first vertical slice end-to-end + Demo 1 (software-engineering-pipeline).
5. **Ports:** pg 5442, API 8100, dashboard 3100.

## Environment discovery (read-only)

### Hardware — excellent
- Apple M5 Pro, 18 cores, 48 GiB unified memory, macOS 26.7.3 arm64.
- Disk: 260 GiB free. Memory pressure: 82% free. No resource concern.

### Toolchain
| Tool | State | Note |
|------|-------|------|
| git 2.54 | ✅ | |
| node v26 | ✅ | dashboard OK |
| go 1.26.3 | ✅ | Demo 1 target OK |
| brew 7.0.13 | ✅ | |
| docker 29.6.1 + compose v5.3.0 | ✅ | running |
| ollama 0.40.19 | ✅ | local inference OK |
| **uv** | ❌ MISSING | needs install |
| **python** | ⚠️ only 3.9.6 | LangGraph needs 3.11+; install 3.12 |
| psql / redis-cli / nats cli | ❌ | clients only; containers exist |
| gemini CLI / antigravity | ❌ | not installed |
| codex CLI | ✅ | `~/.codex/auth.json` present → subscription auth likely |
| claude CLI | ✅ | this session |

### Local models (Ollama :11434) — strong
qwen3.6 (23GB), qwen2.5:14b (9GB), qwen2.5vl:7b, gemma4 (9.6GB),
Gemma-3-Gaia-PT-BR-4b, deepseek-ocr, nomic-embed-text. Enough for all local tasks.

### API keys — ALL UNSET
OPENAI / ANTHROPIC / GOOGLE / GEMINI keys: unset in env + shell rc + no .env.
→ External model-provider adapters buildable but NOT validatable.
→ Codex + Claude agent-runtimes have local subscription auth (usable as AGENT providers, not raw API).

### Docker — existing workload MUST NOT be touched
Running: provengopay-* (14 containers), nfse-pg, nfse-nats. 5 days up.
Occupied ports: 3000, 4222, 4223, 5432, 5433, 6379, 8088, 8090, 8091, 8092.
**Docker VM RAM = 8 GB only** → limits code-exec sandboxes (Postgres fine).
→ My platform MUST use non-conflicting ports (see below).

## Port plan (avoid collisions)
| Service | Port |
|---------|------|
| Postgres (platform) | 5442 |
| API (FastAPI) | 8100 |
| Dashboard (Next.js) | 3100 |
| Prometheus (opt) | 9190 |
| Grafana (opt) | 3200 |
| Ollama (existing) | 11434 (reuse) |

## What I CAN do fully autonomously
- Phase 0: discovery + init + all docs. ✅
- Phase 1: UV project, Postgres container, migrations, LangGraph + PG checkpoints,
  local Llama provider, real local inference, tests. ✅
- Phase 3: agent registry, 12 agents, workflow engine, orchestration strategies,
  engineering-council (local-only participant until keys added). ✅
- Phase 4: workspaces, worktrees, tool registry, Docker sandbox (within 8GB), MCP. ✅
- Phase 5: FastAPI API + Next.js dashboard wired to real backend. ✅ (large effort)
- Phase 6: observability, local-inference benchmarks, reliability tests. ✅
- Demo 1 (software-engineering-pipeline, Go, local models). ✅

## What is BLOCKED (needs you)
1. **uv + python 3.12 install** (`brew install uv python@3.12`) — §34 system-wide dep → approval.
2. **External providers** — no API keys. Options:
   a. Provide OpenAI/Anthropic/Google API keys (enables real external + Demo 2), OR
   b. Use ONLY codex/claude subscription CLIs as agent-runtimes (no raw API, Gemini absent), OR
   c. Build adapters + mark external "unsupported/unvalidated", finish local-only.
3. **Port remap** confirm (plan above).
4. **Docker VM 8GB** — fine for infra; bump if heavy sandboxing wanted (Docker Desktop, your action).
5. Full §32 acceptance + full dashboard + Demo 2 = multi-day; not one unattended pass.

## Autonomy constraints during your absence
- Phone-approvable gates: brew install, destructive ops, merges, external data transmission.
- I will NOT: touch provengopay/nfse containers, download new large models, enable paid API, push remote.
- I will checkpoint progress in IMPLEMENTATION_STATUS.md continuously.

## Recommended autonomous scope (if approved)
Local-first vertical slice end-to-end: Phase 0→1→3(local)→4→6 + Demo 1 + API + minimal
dashboard. Leave external-provider validation + Demo 2 + full dashboard as follow-up when
keys/time available. This hits most §32 criteria with real evidence.
