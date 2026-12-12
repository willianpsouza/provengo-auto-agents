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
- Phase 3: 12-agent roster (config-driven); parallel engineering-council (3 local models,
  isolated) + consolidation/consensus + human-in-the-loop interrupt/resume; execution +
  event persistence; council API endpoint. Go+chi set as generated REST API default.
- Phase 4: controlled tool registry (filesystem + git, permissioned/audited, path-guarded);
  sandbox runner (allow-listed argv, cwd-confined, timeout); workspace + git-worktree manager;
  artifact store (sha256 + DB).
- Phase 5: Next.js dark dashboard (Overview/Providers/Agents/Executions) wired to live API;
  executions API; dashboard compose service.
- Providers: codex + anthropic subscription agent runtimes via host agent-bridge; seated in
  the engineering-council for real multi-provider analysis.
- Phase 6: Prometheus metrics (/api/v1/metrics) + optional profile; idempotency/finish/
  restart-recovery/cancellation tests; OTel scaffold (off by default).
- Demo 1: software-engineering-pipeline generates a Go+chi task API, compiles and tests it
  on the host Go toolchain, with bounded correction and an honest pass/fail gate.
- Dashboard: Workflow Explorer (SVG graphs) + execution detail (events, artifacts, council
  side-by-side).
- Live Activity: SSE stream (/api/v1/stream/events) + dashboard /live real-time monitor.
- Phase 7: evaluation lab — equal task across providers, deterministic grading (go vet+test
  / JSON schema), persisted metrics, evidence-based routing recommendation; API + dashboard.
- Phase 8: final implementation report (docs/FINAL_REPORT.md).
