# TASK-01 — Core Foundation

**Phase:** 1
**Source:** prompt.txt §6, §13, §17, §18, §23 (basic logging), §29 (Phase 1)
**Depends on:** TASK-00

## Objective
Stand up the Python core: dependency management, PostgreSQL, LangGraph execution with
persistent checkpoints, local Llama connectivity, and a first validated vertical slice.

## Scope
- Init Python project; configure UV; pin deps, generate `uv.lock`.
- `pyproject.toml` with core stack: LangGraph, LangChain integrations (as needed), Pydantic,
  FastAPI, Uvicorn, LangGraph PostgreSQL checkpointer, Psycopg.
- PostgreSQL via Docker Compose (dedicated network/volume). `docker-compose.yml`.
- Database migrations framework + initial schema (checkpoints, core metadata tables — §18).
- Provider base interfaces (`providers/base/`) — contracts only.
- Local Llama connectivity (`providers/llama/`); validate REAL local inference (no mocks).
- LangGraph StateGraph execution harness (`engine/orchestration/`).
- PostgreSQL checkpointer wired; verify checkpoint persistence.
- Strongly typed, versioned shared execution state (§17) with explicit reducers.
- Basic structured JSON logging (§23 subset).
- Initial automated tests (pytest) — unit + minimal integration.

## Deliverables
- Running Postgres container; applied migrations.
- Working LangGraph workflow executing against local Llama with persisted checkpoints.
- `langgraph.json`, `Makefile` targets (`up`, `down`, `test`, `lint`, `format`) stubs.

## Constraints
- Native local inference on macOS to keep Apple Silicon acceleration. Docker for infra only.
- Postgres = authoritative state. No Redis/NATS as mandatory deps yet.
- External telemetry disabled by default.

## Acceptance criteria
- [ ] PostgreSQL operational.
- [ ] Local Llama discovered and invoked successfully.
- [ ] LangGraph executes a real workflow.
- [ ] PostgreSQL checkpoints persistent.
- [ ] Initial automated tests pass.
