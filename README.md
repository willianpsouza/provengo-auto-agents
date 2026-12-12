<div align="center">

# ProvengoAutoAgents

**Local-first, multi-provider AI agent orchestration & engineering platform.**

Turns an Apple Silicon Mac into an AI engineering workstation that coordinates specialized
agents across providers with [LangGraph](https://github.com/langchain-ai/langgraph),
persists state in **PostgreSQL**, and uses **local Llama** as primary inference — while
subscription CLIs (Codex, Claude) act as agent runtimes without ever exposing their
credentials to the container.

`local-first` · `multi-provider` · `modular` · `observable` · `secure` · `config-driven`

</div>

---

## Table of contents
- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Providers](#providers)
- [Agents](#agents)
- [Workflows](#workflows)
- [Quick start](#quick-start)
- [The agent-bridge (subscription CLIs)](#the-agent-bridge-subscription-clis)
- [Dashboard](#dashboard)
- [Evaluation lab](#evaluation-lab)
- [HTTP API](#http-api)
- [Make targets](#make-targets)
- [Security model](#security-model)
- [Project layout](#project-layout)
- [Known limitations](#known-limitations)
- [Documentation](#documentation)

---

## What it does

ProvengoAutoAgents runs a roster of role-specialized AI agents (architect, backend, QA,
reviewer, security, …) and orchestrates them into engineering **workflows** with a real
state machine, durable checkpoints, human-in-the-loop approvals, and permissioned code
execution confined to isolated workspaces.

Highlights:

- **Real multi-provider orchestration** — local Llama for inference, plus Codex and Claude
  wired in as *agent runtimes* through a host bridge (no API billing, no keys in the app).
- **Engineering council** — fan-out the same requirement to multiple providers in isolation,
  then consolidate with a neutral local arbiter and a human-approval gate.
- **Software engineering pipeline** — spec → code generation → **real `go build` + `go test`**
  on the host toolchain → bounded self-correction → honest pass/fail gate.
- **Evaluation lab** — submit an equal task to every provider, grade **deterministically**
  (compile + test for code, schema validation for structured output), persist metrics, and
  derive an **evidence-based** routing recommendation (no hardcoded rankings).
- **Live observability** — JSON logs with secret redaction, Prometheus metrics, an OTel
  scaffold, and a real-time SSE activity feed in the dashboard.
- **Safe by default** — localhost-only binding, paid-API and external-data hard gates off,
  secrets never logged or committed, human approval before destructive/publish/merge/deploy.

---

## Architecture

Seven planes, each independently replaceable:

| Plane | Responsibility | Tech |
|-------|----------------|------|
| **Management** | API, CLI, dashboard | FastAPI, Typer, Next.js 15 |
| **Control** | Orchestration, agent registry, routing, policy | LangGraph `StateGraph` |
| **Inference** | Model providers | local Llama (Ollama); API adapters deferred |
| **Execution** | Code runners, git worktrees, sandboxes | allow-listed argv, cwd-confined |
| **Communication** | Events / activity stream | SSE (NATS optional) |
| **Persistence** | State, checkpoints, artifacts | PostgreSQL + `AsyncPostgresSaver` |
| **Observability** | Logs, metrics, traces | structlog, prometheus_client, OTel |

```
                         ┌──────────────── host (macOS, Apple Silicon) ────────────────┐
                         │                                                              │
  ┌───────── Docker ─────┼──────┐     host.docker.internal:11434      ┌──────────────┐  │
  │  FastAPI :8100       │      │ ──────────────────────────────────▶ │ Ollama/Llama │  │
  │  LangGraph engine    │      │                                     └──────────────┘  │
  │  Next.js :3100       │      │     AGENT_BRIDGE_URL (token-gated)   ┌──────────────┐  │
  │  Postgres :5442      │      │ ──────────────────────────────────▶ │ agent-bridge │──┼─▶ codex / claude CLIs
  └──────────────────────┼──────┘                                     │ (host, auth) │  │   go build / go test
                         │                                            └──────────────┘  │
                         └──────────────────────────────────────────────────────────────┘
```

The app is containerized (Python 3.12); **Ollama runs natively on the host** for Apple-Silicon
acceleration; subscription CLIs run on the host behind a token-gated bridge so their auth never
enters the container. Ports (`5442`, `8100`, `3100`) are chosen to avoid existing host services.

---

## Providers

Provider abstraction separates two contracts:

- **`ModelProvider`** — `chat` / `stream` (e.g. local Llama).
- **`AgentProvider`** — `run_task` (Codex, Claude as autonomous agent runtimes).

Each carries a `BillingMode`:

| Provider | Kind | Billing | Notes |
|----------|------|---------|-------|
| `llama` | model | `local` | Ollama on host, primary inference, always on |
| `codex` | agent | `subscription` | via agent-bridge; enabled when bridge token set |
| `anthropic` | agent | `subscription` | via agent-bridge (`claude` CLI) |
| OpenAI/Anthropic/Google **API** | model | `api_billed` | **disabled** — `ALLOW_PAID_API=false` |

Subscription CLIs are **not** metered API credits — the platform never enables paid API
billing without explicit authorization. See [`PROVIDERS.md`](PROVIDERS.md).

---

## Agents

14 config-driven agents, each `agents/<id>/agent.yaml` + `system.md`, all producing
schema-validated output. Adding an agent needs **no engine change**.

`architect` · `supervisor` · `backend` · `frontend` · `database` · `security` · `sre` ·
`qa` · `reviewer` · `writer` · `researcher` · `performance` · `codex-engineer` (Codex runtime) ·
`claude-architect` (Claude runtime)

---

## Workflows

- **`single-agent`** — run one agent against a requirement.
- **`engineering-council`** — parallel fan-out to multiple providers (isolated), neutral
  consolidation by a local arbiter, human-approval checkpoint; participant + consolidation
  outputs persisted as artifacts and shown side-by-side in the dashboard.
- **`software-engineering-pipeline`** — architect spec → Codex generates a Go + [chi] service
  → host `go build` / `go test` → bounded fix loop (≤2) → gate returns `COMPLETED` **only if
  build *and* tests pass**.

[chi]: https://github.com/go-chi/chi

---

## Quick start

**Prerequisites:** Docker Desktop, [Ollama](https://ollama.com) running on the host with a
model pulled (e.g. `ollama pull llama3.1`), Go toolchain on host (for code pipelines), GNU Make.

```bash
git clone https://github.com/willianpsouza/provengo-auto-agents.git
cd provengo-auto-agents

cp .env.example .env            # then set AGENT_BRIDGE_TOKEN (openssl rand -hex 16)
make doctor                     # validate host: docker, ollama, ports, config
make setup                      # build images
make up                         # start postgres + api (127.0.0.1 only)
make migrate                    # apply schema
make test                       # run the test suite

# optional: enable subscription agent runtimes (separate terminal, on the HOST)
make agent-bridge

make demo                       # software-engineering-pipeline (generate → build → test)
make council                    # multi-provider engineering council
make evaluate                   # provider evaluation lab
```

Dashboard → <http://127.0.0.1:3100> · API docs → <http://127.0.0.1:8100/docs>

---

## The agent-bridge (subscription CLIs)

Codex and Claude run as **subscription CLIs on the host** — their logins never belong in a
container. `scripts/agent_bridge.py` (stdlib only) exposes a tiny token-gated HTTP service the
app calls:

- `GET /health` — which runtimes are available (`codex`, `claude`, `go`)
- `POST /run` — run an agent task (optional workspace-write for Codex)
- `POST /sandbox` — allow-listed host commands (`go`, `gofmt`) confined to a workspace

Start it yourself (it holds your auth):

```bash
make agent-bridge   # exports AGENT_BRIDGE_WORKSPACES=$(pwd)/workspaces, binds locally
make bridge-dev     # same, under a Go supervisor: auto-reload on change + respawn on crash
```

When `AGENT_BRIDGE_TOKEN` is unset the platform still runs fully on local Llama.

---

## Dashboard

Next.js 15 dark dashboard (App Router), 7 live views:

**Overview** · **Projects** · **Live Activity** (real-time SSE feed of what agents are doing)
· **Providers** (health) · **Agents** · **Workflows** (SVG topology graphs) · **Executions**
(history → detail: events timeline, artifacts, council proposals side-by-side) ·
**Evaluation Lab** (per-category preferred provider, correctness, latency).

### Projects

Register a local host directory (under the agent-bridge `PROJECTS_ROOT`, default
`~/Programas`); a subscription agent runtime (codex/claude, read-only, host-side) investigates
the code and stores a **capability profile** (languages, build/test commands, entrypoints, how
the platform can help). From a project you can launch a council or pipeline run scoped to it,
and every run is kept in the project's history. The investigation stays on the host — no
project source is transmitted externally. Applying changes to a project remains a human action.

---

## Evaluation lab

Runs an equal task across all registered providers and grades with **deterministic tools**:

- **Code tasks** — `go vet` (compiles the package) + `go test` (runs the tests) on the host.
- **Structured tasks** — JSON parse + required-key schema validation.

Metrics persist to the `evaluations` table; a routing recommendation is ranked by measured
**correctness, then latency** — never hardcoded. Example measured run:

| Category | anthropic | codex | llama | preferred |
|----------|-----------|-------|-------|-----------|
| `code-go` | ✅ ~6.1 s | ✅ ~8.1 s | ❌ | **anthropic** |
| `structured` | ✅ | ✅ | ✅ ~1.9 s | **llama** |

```bash
make evaluate
# or: POST /api/v1/evaluations   ·   GET /api/v1/evaluations
```

Add task categories by extending `DEFAULT_TASKS` in `src/provengo/evaluations/__init__.py`.

---

## HTTP API

Base `http://127.0.0.1:8100` · OpenAPI at `/docs`.

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/health` · `/api/v1/ready` | liveness / readiness |
| GET | `/api/v1/metrics` | Prometheus exposition |
| GET | `/api/v1/providers` · `/api/v1/models` | provider health, available models |
| GET | `/api/v1/agents` | registered agents |
| GET | `/api/v1/workflows` | workflow topology (nodes/edges) |
| POST | `/api/v1/workflows/{id}/execute` | run a workflow (delegates reserved ids) |
| POST | `/api/v1/workflows/engineering-council/execute` | run the council |
| POST | `/api/v1/workflows/software-engineering-pipeline/execute` | run the pipeline |
| GET | `/api/v1/executions` · `/api/v1/executions/{id}` | history, detail (events + artifacts) |
| GET | `/api/v1/artifacts/{id}` | artifact content (confined read) |
| GET | `/api/v1/stream/events` | **SSE** live activity feed |
| POST / GET | `/api/v1/evaluations` | run / aggregate evaluations |

---

## Make targets

`help` `doctor` `setup` `up` `down` `restart` `status` `dev` `logs` `migrate` `shell`
`test` `test-unit` `test-integration` `lint` `format` `benchmark` `evaluate` `observability`
`demo` `council` `agent-bridge` `providers` `agents` `backup` `restore`

Run `make help` for the full list with descriptions.

---

## Security model

- **Localhost-only** binding + `TrustedHostMiddleware`; CORS limited to the dashboard origin.
- **Hard gates off by default:** `ALLOW_PAID_API=false`, `ALLOW_EXTERNAL_DATA=false`.
  CONFIDENTIAL data stays local; no external transmission without explicit authorization.
- **Secrets** never logged (structlog redaction) and never committed (`.env` git-ignored; only
  `.env.example` is tracked). Subscription credentials live on the host, never in the container
  or exposed to agents.
- **Human approval** required before destructive / publish / merge / deploy actions.
- Code execution is **permissioned and audited**, with an allow-listed argv sandbox confined to
  isolated git-worktree workspaces.

Full detail in [`SECURITY.md`](SECURITY.md).

---

## Project layout

```
src/provengo/
  api/            FastAPI app + routes
  cli/            Typer CLI
  engine/         orchestration, state, registry, execution, sandbox, worktrees
  providers/      base contracts, llama, agent_runtime (codex/anthropic), gateway
  workflows/      engineering_council, software_engineering
  evaluations/    eval tasks, graders, routing recommendation
  persistence/    migrations, repositories, checkpoints
  observability/  logging, metrics, tracing
  tools/          permissioned fs/git/artifact registry
agents/           14 agent configs (agent.yaml + system.md)
frontend/         Next.js dashboard
scripts/          agent_bridge.py (host)
docs/             FINAL_REPORT and guides
```

---

## Known limitations

- External **API model providers** (OpenAI/Anthropic/Google API) are not wired — subscription
  CLIs are used instead; no keys present. Gemini CLI absent (documented unsupported).
- The evaluation lab ships two seed task categories (Go code, structured JSON); extend as real
  projects arrive.
- Sandbox network isolation inside the app container is soft; hard isolation + the Go toolchain
  run via the host agent-bridge (not DinD).
- OTel is a scaffold (off by default; needs the `.[otel]` extra to activate).

---

## License

[Apache License 2.0](LICENSE) © 2026 Willian De Souza. Permissive: use, modify and
redistribute freely, including commercially, provided you keep the copyright/license notice
and state significant changes; includes an express patent grant. No notification of use is
required (no standard license imposes that), but a note or a star is always welcome.

---

## Documentation

[`ARCHITECTURE.md`](ARCHITECTURE.md) (ADRs) · [`PROVIDERS.md`](PROVIDERS.md) ·
[`SECURITY.md`](SECURITY.md) · [`ENVIRONMENT.md`](ENVIRONMENT.md) ·
[`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md) · [`ROADMAP.md`](ROADMAP.md) ·
[`CHANGELOG.md`](CHANGELOG.md) · [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) ·
[`docs/EVOLVING.md`](docs/EVOLVING.md) (dogfooding: evolve the platform with itself) ·
phase breakdown in [`tasks/`](tasks/).
