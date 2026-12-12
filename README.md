# ProvengoAutoAgents

Local Multi-Provider AI Agent Orchestration & Engineering Platform. Turns an Apple Silicon
Mac into an AI engineering workstation that coordinates specialized agents across providers
using **LangGraph**, persisting state in **PostgreSQL**, with **local Llama** as primary inference.

Local-first · multi-provider · modular · observable · secure · config-driven.

## Architecture (planes)
Management (API/CLI/dashboard) · Control (LangGraph, registry, routing, policy) ·
Inference (OpenAI/Anthropic/Google/local Llama) · Execution (workers, worktrees, sandboxes) ·
Communication (events; NATS optional) · Persistence (PostgreSQL) · Observability (JSON logs, Prometheus, OTel).

See `ARCHITECTURE.md`, `tasks/` (phase breakdown), `tasks/FEASIBILITY.md` (pre-flight).

## Quick start
```bash
cp .env.example .env
make doctor      # validate host (docker, ollama, ports)
make setup       # build images
make up          # start postgres + api (127.0.0.1 only)
make migrate     # apply schema
make test        # run tests
make demo        # software-engineering-pipeline (real local inference)
make providers   # provider health
make agents      # registered agents
```

## Runtime model
- App runs in Docker (Python 3.12). Postgres in Docker. **Ollama native on host**
  (Apple Silicon accel), reached at `host.docker.internal:11434`.
- Ports: Postgres `5442`, API `8100`, dashboard `3100` (chosen to avoid existing host services).

## Safety defaults
- External paid API disabled (`ALLOW_PAID_API=false`); external data transmission disabled
  (`ALLOW_EXTERNAL_DATA=false`). CONFIDENTIAL data stays local. Secrets never logged.
- Human approval required for destructive/publish/merge/deploy actions.

Status: `IMPLEMENTATION_STATUS.md`. Security: `SECURITY.md`. Providers: `PROVIDERS.md`.
