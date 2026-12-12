# TASK-05 — Management API & Dashboard

**Phase:** 5
**Source:** prompt.txt §21, §22, §29 (Phase 5)
**Depends on:** TASK-03 (API over orchestration), TASK-04 (artifacts)

## Objective
Expose a versioned FastAPI management API with real-time event streaming, and a
professional dark-mode Next.js dashboard bound to the real backend (no fake data).

## Scope — REST API (`api/`)
- Versioned FastAPI `/api/v1/*` endpoints (§21): health, ready, models, providers(+health),
  agents (CRUD), workflows (+execute), projects, executions (+events/tasks/artifacts/approve/
  reject/resume/cancel), evaluations, metrics.
- OpenAPI docs, input validation, structured errors, correlation IDs, pagination, filtering.
- Real-time execution streaming via SSE or WebSockets.
- Bind localhost by default; local access protection incl. anti-DNS-rebinding / unauthorized
  browser requests. Never expose to external networks.

## Scope — Dashboard (`frontend/`)
Next.js + React + TypeScript + Tailwind + React Flow (graph viz). Dark mode. Real backend only.
Modules (§22): Overview, Provider Management, Agent Registry, Workflow Explorer (interactive
graph), Execution Monitor (real-time timeline), AI Engineering Council (side-by-side,
agree/disagree, evidence), Project Management, Artifact Explorer, Model Management,
Evaluation Lab, System Settings.

## Constraints
- Do NOT populate dashboard with hardcoded demo metrics.
- ESLint for frontend quality; Playwright reserved for e2e (TASK-08).

## Acceptance criteria
- [ ] Dashboard displays real execution information.
- [ ] Workflow graphs visible.
- [ ] Provider health visible.
- [ ] Generated artifacts inspectable.
- [ ] API localhost-bound with local access protection.
