# CHANGELOG

## [0.1.0] - 2026-12-12 (unreleased)
### Added
- Phase 0: environment discovery (ENVIRONMENT.md), repo init, full project tree, core docs.
- Phase 1 (core): containerized Python 3.12 app, Postgres compose, settings, structured JSON
  logging with secret redaction, typed/versioned execution state, agent registry (YAML+md),
  LangGraph single-agent + sequential orchestration, Postgres checkpointer, migrations.
- Providers: base contracts (model/agent, billing modes, capabilities), local Llama (Ollama),
  gateway with paid-API + external-data safety gates.
- API: FastAPI (health/ready/providers/models/agents/execute), localhost + TrustedHost.
- CLI: providers / agents / run. Makefile (§28 targets). doctor.sh.
- Benchmark harness (local inference). Demo 1 architect slice. Tests (unit + integration).
- Task breakdown (tasks/) + feasibility analysis.
