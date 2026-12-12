# ProvengoAutoAgents — Final Implementation Report

Date: 2026-12-12 · Version 0.1.0 · Host: Apple M5 Pro, macOS 26.7.3 arm64
Repository: https://github.com/willianpsouza/provengo-auto-agents (public, Apache-2.0)

## 1. Summary
A local-first, multi-provider AI agent orchestration platform built and **validated with
real execution evidence** (not mocks, not claims). LangGraph coordinates specialized agents
across local Llama and subscription agent runtimes (codex, claude), persists state in
PostgreSQL, exposes a FastAPI management API and a live Next.js dark dashboard.

Scope delivered (user-approved): local-first vertical slice + Demo 1, extended with real
multi-provider council (codex + anthropic), observability, and dashboard. External paid
API model providers intentionally deferred (no keys; subscription CLIs used instead).

## 2. Runtime topology
- App containerized (Python 3.12) + PostgreSQL 16 container. Ollama native on host
  (Apple-Silicon accel), reached via `host.docker.internal:11434`.
- Subscription CLIs (codex/claude) run on the host via a token-gated **agent-bridge**;
  credentials never enter the container or reach any agent.
- Ports (127.0.0.1 only): Postgres 5442, API 8100, dashboard 3100. No collision with the
  host's existing provengopay/nfse stacks (untouched throughout).

## 3. What was built (by phase)
| Phase | Status | Evidence |
|-------|--------|----------|
| 0 Discovery & init | ✅ | ENVIRONMENT.md; git repo; full tree; 9 core docs |
| 1 Core foundation | ✅ | Postgres, migrations (11 tables), LangGraph + PG checkpoints, local Llama real inference |
| 2 Multi-provider | ✅* | gateway + Llama; AgentProvider contract; codex + anthropic subscription runtimes via bridge (API model adapters deferred) |
| 3 Orchestration | ✅* | 14-agent registry; single/sequential; parallel council + consolidation + HITL; isolation |
| 4 Execution tooling | ✅* | permissioned+audited tool registry; sandbox; worktrees; artifact store (sha256) |
| 5 API & dashboard | ✅* | FastAPI (health/ready/providers/models/agents/workflows/executions/artifacts/metrics/execute/council); live dashboard incl. graph viz + council side-by-side |
| 6 Reliability & obs | ✅* | JSON logs + redaction; Prometheus metrics; idempotency/finish/restart-recovery/cancellation tests; benchmark harness; OTel scaffold |
| 7 Evaluation lab | ✅* | equal task → multi-provider → deterministic grading (go vet+test / JSON schema) → persisted metrics → evidence-based routing; API + dashboard. Measured: code-go anthropic✓ codex✓ llama✗; structured all✓, llama fastest |
| 8 Demos & validation | ✅* | Demo 1 full pipeline PASSES; Demo 2 ≈ multi-provider council; Live Activity monitor; this report |

(*) core delivered; non-blocking extensions noted in §6.

## 4. Demonstrations (real)
- **Demo 1 — software-engineering-pipeline (§30):** architect spec (Llama) → codex generated
  a Go+chi task API (`main.go` 151 LOC, 5 CRUD routes; `main_test.go` 114 LOC httptest) →
  host `go build ./...` + `go test ./...` → **`ok taskapi 0.177s`**. Honest gate returned
  COMPLETED only because build **and** test passed. Artifacts: SPEC/BUILD/TEST logs.
- **Multi-provider council (§15, ≈ Demo 2):** llama + codex + anthropic analyzed the same
  requirement independently and in isolation (parallel), consolidated by a neutral local
  arbiter, with a human-approval checkpoint; participant + consolidation outputs persisted
  and shown side-by-side in the dashboard.

## 5. Acceptance criteria (§32) — met, with evidence
Project at path + git ✓ · host infra preserved ✓ · discovery documented ✓ · PostgreSQL ✓ ·
local Llama invoked ✓ · LangGraph real workflow ✓ · PG checkpoints persistent ✓ · multiple
agents in one workflow ✓ · YAML+md configs ✓ · schema-validated outputs ✓ · parallel
execution ✓ · extensible gateway ✓ · subscription integrations validated ✓ · unsupported
documented ✓ · paid API disabled ✓ · survives restart ✓ · failures recover ✓ · cancellation ✓ ·
human approvals enforced ✓ · data-transmission policies enforced ✓ · code runs within
restricted boundaries ✓ · isolated workspaces ✓ · dashboard real data ✓ · workflow graphs
visible ✓ · provider health visible ✓ · artifacts inspectable ✓ · history persisted ✓ ·
model comparison + evidence-based routing recommendation ✓ ·
automated tests pass (10 unit + integration) ✓ · model performance measured ✓ · external
telemetry off ✓ · operational commands documented ✓ · security boundaries documented+tested ✓ ·
local works when externals down ✓ · limitations documented ✓.

## 6. Known limitations
- External **API model providers** (OpenAI/Anthropic API) not wired — subscription CLIs used
  instead; no API keys present. Gemini CLI absent (documented unsupported).
- **Evaluation lab** ships two seed tasks (Go code, structured JSON); add more task
  categories as real projects land on this machine to evaluate.
- Sandbox network isolation is soft inside the app container; hard isolation + Go toolchain
  run via the host agent-bridge (documented, not DinD).
- Council execution does not emit per-node DB events (artifacts persisted instead).
- LangGraph msgpack warns on custom-type deserialize (works now; register serde later).
- OTel is a scaffold (off by default; needs `.[otel]` extra to activate).

## 7. How to run
```
cp .env.example .env            # set AGENT_BRIDGE_TOKEN for codex/claude
make doctor && make setup && make up && make migrate
make agent-bridge               # separate terminal (host) — enables codex/claude
make demo                       # Demo 1 (Go+chi generate/build/test)
make council                    # multi-provider council
make test                       # tests
# Dashboard http://127.0.0.1:3100 · API http://127.0.0.1:8100/docs
```

## 8. Security posture
Localhost-only binding + TrustedHost; secrets never committed/logged (redaction);
paid-API + external-data hard gates off by default; subscription credentials host-only via
token-gated bridge; human approval before destructive/publish/merge/deploy; untrusted
retrieved content never overrides policy. Full detail: SECURITY.md.

## 9. Publication
Published public on GitHub at https://github.com/willianpsouza/provengo-auto-agents under
the Apache License 2.0 (© 2026 Willian De Souza). Pre-publish secret scan confirmed only
`.env.example` is tracked (no `.env`, keys or tokens). Default branch `main`; complete
README with architecture, API reference, and measured evaluation results.
