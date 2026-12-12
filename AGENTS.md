# AGENTS.md — Persistent Engineering Instructions

Operate as a Principal Software Engineer delivering ACTUAL working software (§35).

## Non-negotiables
- Evidence-based: never claim a component works until executed + validated. Never fabricate
  test/benchmark/provider-availability results. Never silently replace required functionality with mocks.
- Local-first; prefer existing functional installs; external telemetry off by default.
- Safety gates honored: no paid API or external data transmission without explicit authorization.
- Human approval before destructive/publish/merge/deploy actions.
- Never touch unrelated host containers/services (provengopay-*, nfse-*).
- Secrets never committed or logged.
- Maintain IMPLEMENTATION_STATUS.md as the authoritative progress record.

## Agent roster (§12)
supervisor, architect, backend, frontend, database, security, sre, qa, reviewer, writer,
researcher, performance. Config-driven: `agents/<id>/agent.yaml` + `system.md`. All produce
structured, schema-validated output. Adding an agent must not require engine changes.

## Conventions
- Python package: `src/provengo/<plane>`. Tests mirror under `tests/`.
- Ports: pg 5442, API 8100, dashboard 3100. Run via `make`.
- Decisions recorded as ADRs in ARCHITECTURE.md.
