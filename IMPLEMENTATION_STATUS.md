# IMPLEMENTATION_STATUS.md

Authoritative record of ACTUAL progress (§29). No criterion marked done without evidence.

Last updated: 2026-12-13.

## Scope (user-approved)
Local-first vertical slice + Demo 1. Containerized app, host Ollama, codex/claude as agent
runtimes, external raw APIs deferred. See `tasks/FEASIBILITY.md`.

## Phase status
| Phase | Status | Notes |
|-------|--------|-------|
| 0 Environment discovery | ✅ DONE | ENVIRONMENT.md; project + git init; full tree; docs |
| 1 Core foundation | ✅ DONE | built, up, migrated, real inference + checkpoint + restart recovery validated |
| 2 Multi-provider | ✅ MOSTLY | gateway + base + Llama; AgentProvider contract + codex + anthropic (claude) subscription runtimes via host agent-bridge, registered + node-dispatchable; OpenAI/Anthropic API model adapters deferred (no keys) |
| 3 Orchestration | ✅ DONE | registry (12 agents) + single/sequential + parallel council + consolidation + HITL interrupt/resume + persistence; R-round adversarial **debate** (barrier rounds + rebuttal + arbiter + HITL); **dynamic-decomposition** (runtime planner → parallel workers → aggregator). All validated live local + persisted |
| 4 Engineering execution | ✅ MOSTLY | tool registry (fs/git, permissioned/audited) + sandbox runner + workspace/worktree + artifact store (sha256) validated; **Go container sandbox** done (ephemeral golang, no-net/read-only/non-root/capped, offline host modcache; Demo 1 build+test green in-container); MCP pending (deferred by user) |
| 5 API & dashboard | ✅ DONE | FastAPI (health/ready/providers/models/agents/executions/execute/council/debate/decomposition); Next.js dashboard live on real backend; execution detail now renders a strategy-aware **flow graph** (SVG layered DAG from artifacts: council/debate-rounds/decomposition fan-out) + **monitor** event timeline with duration bars |
| 6 Reliability & observability | ✅ DONE | JSON logging + redaction + benchmark; Prometheus metrics (/api/v1/metrics); idempotency + finish + restart-recovery tests; **OTel** tracing instrumented (span() around agent/council/debate/decompose; console/OTLP exporter; OFF by default, graceful no-op when the otel extra is absent); **cooperative cancellation** (per-execution flag, every node short-circuits to CANCELLED, POST /executions/{id}/cancel) validated live mid-run + unit-tested |
| 7 Evaluation lab | ✅ DONE | equal task → multi-provider → deterministic grading (go vet+test / JSON schema) → persisted metrics → evidence-based routing recommendation; API + dashboard Evaluation Lab |
| 8 Demos & final validation | ✅ DONE | Demo 1 full pipeline PASSES; Demo 2 ≈ multi-provider council; final report at docs/FINAL_REPORT.md |

## Components built (files)
- Config: pyproject.toml, docker-compose.yml, Dockerfile, Makefile, .env.example, .gitignore, .dockerignore
- settings.py, observability/logging
- providers: base (contracts, billing modes, capabilities), llama (Ollama client), gateway (registry + safety gates)
- engine: state (typed/versioned + reducers), registry (YAML+md loader), orchestration (agent nodes, single/sequential), execution (runner + PG checkpoint)
- persistence: migrate.py + 0001_init.sql, checkpoints (Postgres saver)
- api/main.py, cli/main.py
- tools/benchmark/local_inference.py
- workflows/software_engineering/run.py (Demo 1 slice)
- agents/architect (agent.yaml + system.md)
- tests: unit (state, registry, logging redaction, gateway gates), integration (llama health)
- scripts/doctor.sh

## Validation evidence (2026-12-12)
- [x] Docker image builds — `provengo-autoagents-api:latest` (1.37GB), EXIT=0
- [x] Stack up — postgres healthy, api up (127.0.0.1:8100 / :5442)
- [x] Migrations applied — 0001_init; 7 domain tables + 4 LangGraph checkpoint tables
- [x] Tests pass — 7/7 (unit: state, registry, logging redaction, gateway gates; integration: real llama health)
- [x] Integration: real local inference — Ollama qwen2.5:14b via host.docker.internal (POST /api/chat 200)
- [x] LangGraph workflow runs + PG checkpoint persists — exec 26fc7088…, COMPLETED, 32.8s, 959 tokens; 3 checkpoint rows
- [x] Restart recovery — `docker compose restart`; 3 checkpoints survived (named volume)
- [x] API real data — /health /ready /providers /models /agents return live backend state
- [x] Safety — external telemetry off, paid-API gate (test proves block), secret redaction (test)

## Phase 3-5 validation evidence (2026-12-12)
- [x] Parallel council — 3 local models (qwen2.5:14b, gemma4, qwen2.5vl:7b) ran concurrently, isolated
- [x] Consolidation/consensus — structured Agreements/Disagreements/ADR from local model
- [x] HITL — `interrupt_before` paused at human_approval; injected decision resumed → COMPLETED
- [x] Executions persisted + served via /api/v1/executions
- [x] Tool registry — fs/git tools permissioned + audited; path-traversal guard blocks escape
- [x] Sandbox — allow-listed binary, cwd-confined, timeout; ran python → exit 0
- [x] Workspace/worktree + artifact store (sha256 + DB row)
- [x] Dashboard — live Overview/Providers/Agents/Executions on real API (no hardcoded data)
- [x] Agent-runtime providers — AgentProvider contract; codex + anthropic registered (kind=agent,
      subscription); host agent-bridge (token-gated); codex `exec --json` + claude `-p` validated on
      host; 14 agents incl. codex-engineer/claude-architect; node dispatch routes provider→runtime.
- [x] LIVE end-to-end (2026-12-12, bridge up): all 3 providers healthy (llama/codex/anthropic);
      codex-engineer → real codex subscription answer (COMPLETED, usage captured); claude-architect
      → real claude subscription answer (COMPLETED); both persisted; dashboard Providers all green.
- [x] DEMO 1 (§30, 2026-12-12): software-engineering-pipeline — architect spec (llama) → codex
      generated a real Go+chi task API (main.go 151 LOC, 5 CRUD routes; main_test.go 114 LOC httptest)
      into workspaces/task-api → host `go build ./...` + `go test ./...` → `ok taskapi 0.177s`.
      status COMPLETED (build_ok + test_ok both true; honest gate would FAIL otherwise).
      Artifacts: SPEC.md, BUILD.log, TEST.log.
- [x] MULTI-PROVIDER council (§15): engineering-council now seats llama + codex + anthropic,
      independent + isolated, in parallel (codex 15.9s, claude 32.2s, llama 34.9s); consolidation on
      local Llama (neutral, free); HITL → COMPLETED. Falls back to local-model diversity if no runtimes.

## Platform layer — post-foundation (2026-12-13)
Beyond the phased slice: PAA becoming a development platform over the user's real portfolio
(91 repos under ~/Programas). Backlog `tasks/PLATFORM_GAPS_EXECUTION.md` — 6/6 closed + homologated.

| # | Capability | Status | Evidence |
|---|-----------|--------|----------|
| — | **Go investigator** (ADR-0004) | ✅ DONE | module `provengo/investigator`; probes tech/runtime/libs/docker/readme/git/tests publish `paa.project.fact.<kind>` to NATS; in-API sink → Postgres (pooled); mapper refreshes 90s + emits `discovered` on boot. `make run-dev` runs the legion under a Go bridge-supervisor (watch+reload). |
| 1 | Monorepo-aware libs/tech probe | ✅ DONE | walks root + subdirs (depth≤2), prefixes libs by subpath; parses go.mod/package.json/pyproject(PEP621+poetry, bracket-aware)/requirements. Live: PAA None→35, ProvengoManager None→**89** across 11 subprojects. `945d1bf` |
| 2 | Capability profile from facts | ✅ DONE | languages/frameworks/build_cmd/test_cmd/summary derived from probe facts (`profile_from_facts`), persisted via `save_capability` (no status clobber). **Every onboarded project populated** (18/18 + Dart). `9b6b702` |
| 3 | Execution reaper (TTL) | ✅ DONE | `fail_stale` flips PENDING/RUNNING past `execution_ttl_seconds` → FAILED + timeout event; excludes AWAITING_APPROVAL (HITL safe); lifespan background task; metric `executions_reaped_total`. Integration test. `b45b17b` |
| 4 | Workflows gallery | ✅ DONE | GET /api/v1/workflows catalogue + dashboard SVG DAGs for 5 workflows (single-agent, engineering-council, software-pipeline, **debate**, **decomposition**); favicon. `3b13462` |
| 5 | **Close the loop** — reviewable change | ✅ DONE | project-change workflow: offline clone (confined to WORKSPACES, branch `paa/<exec8>`) → spec → codex codegen → single-module Go build/test gate (go.work multi-module = "not verified", never a faked pass) → commit → CHANGE.diff artifact. **B2 apply**: `git fetch` lands a LOCAL branch ref in the real repo — no push, no checkout, working tree untouched, reversible. Bridge: /project/clone, /workspace/commit-diff, /project/land-branch. API: /projects/{id}/propose-change + /apply-change. UI: "Propose code change" + gated Apply. Validated real on GoObjectStorage3 (codex found real /health+/ready, generated docs/HEALTH.md, COMPLETED, clean diff); test branch/workspaces cleaned up after. `2265a73` |
| 6 | Dart/Flutter probe | ✅ DONE | scan.go detects pubspec.yaml→dart; `parsePubspec` reads deps+dev_deps (skips flutter SDK pseudo-entries). ProvengoDigitals tech ['dart'], 8 libs, languages ['Dart']. `f7b5369` |

Also this session: executions reaper + orphan-reap for scale; System monitor page (investigator load, PG pool, facts-by-probe); project capability derivation wired into onboarding.

**Archive a project directory (stop probing).** `projects.archived` flag (migration 0005);
`POST /api/v1/projects/{id}/archive` toggles it; `GET /api/v1/projects/archived-names` is polled by
the investigator mapper each scan cycle — archived directories are skipped, so no discovered/refresh
event is published and no probe runs for them. Fetch failure → probe everything (safe default, never
a hole). UI: Archive/Unarchive button on project detail + dimmed "archived" badge on the home list.
Verified live: archived a project, its facts froze (updated_at unchanged across a refresh cycle)
while a control project's advanced; archived is orthogonal to status (onboarded preserved). Full
round-trip exercised in the browser (button → badge flip → restore), 0 console errors.

**E2E homologation (2026-12-13, live backend, browser):** Overview · Projects · Project-detail ·
System · Workflows all render with correct data, **0 console errors**. System: 1 investigator
healthy, 91 projects, 637 facts (fresh), PG 7/100, 22ms latency, 7 probes × 91. Full pytest 44 green;
investigator go build/vet/test green.

**Full-stack generation — Next.js + Go, end-to-end (2026-12-13).** PAA now generates BOTH tiers of
a web app and verifies each honestly. Canonical stack as data (`src/provengo/stacks.py`, `NEXTJS_GO`)
derived from the real portfolio (ProvengoManager / ProvengoONE / ProvengoOnFlow all ship Next.js 16 +
React 19 + TS + Tailwind 4 + zustand + vitest over Go/go-chi). New `full-stack-pipeline`
(`workflows/fullstack/pipeline.py`): spec (llama) → codex codegen per tier → build/test gate →
bounded fix. Honest gate (§30): COMPLETED only if backend `go build`+`go test` AND frontend
`npm install`+`next build`+vitest all pass. Build sandbox extended with a node path
(`node:24-alpine`, allow {npm,npx,node}); **confined network** granted only to dependency-fetching
npm verbs (ci/install/update/add) — all else `--network none`; hardening unchanged (read-only
rootfs, non-root, capped, no-new-privileges, --rm). API: `POST /api/v1/workflows/full-stack-pipeline/execute`.
- Sandbox node path proven in isolation: `node --version` → v24.18.0 (container, net off);
  `npm install` → net on (bridge), package fetched, node_modules populated, in hardened container.
- Proof run (exec `2663f65a`, **COMPLETED**): codex generated a real Tasks app — backend main.go
  166 LOC (chi, 5 CRUD routes under /api/tasks, CORS for :3000) + main_test.go 78 LOC; frontend App
  Router with a zustand store fetching the backend + a vitest test. Gates: backend go build/test ok
  (`ok taskapi 0.001s`); frontend install + next build + vitest (1 passed). `b4f4d23`
- E2E homologation (live, Playwright): generated app started for real (Go backend :8080 native +
  Next.js frontend :3000 in a node:24 container). Page loaded, task added via the browser UI
  (count 1→2), round-trip confirmed on the backend (`id:2` persisted). 0 functional console errors.

**Design quality — Impeccable-grade generated frontends (2026-12-14).** Ported the Impeccable skill's
Operate-mode quality floor (craft-floor + operate) into PAA as data (`src/provengo/design/house_design.py`,
`OPERATE_DESIGN_BRIEF` v1.0.0) — codex has no access to the skill, so the rules travel in the prompt.
Frontend codegen now injects the brief; an advisory design review (local llama, free) reads the
generated source, writes `DESIGN_REVIEW.md`, and drives one build-safe refinement pass by codex
BEFORE the honest build/test gate (a bad edit is still caught). Design is never a faked pass/fail.
- Proof (exec `3dafa0f1`, **COMPLETED**, brief 1.0.0): same requirement/base prompt as the plain run;
  review flagged 8 concrete refinements (tuned sans, fixed rem scale, restrained green palette,
  component states, skeleton loading, teaching empty state, themed `::selection`, contrast); codex
  applied them; all gates still green. Live homologation: plain single column → app-shell with
  sidebar nav, accent, drawn icons, status badges, labeled fields and real hierarchy. `2ed568b`

**Plugin adoption — levelling up (2026-12-14, direction set).** Map recognized Claude-Code plugins to
PAA's weak spots, adopting the *pattern* (these are CC skills, not Python libs): **Superpowers** →
process/skill discipline for agents (brainstorm→plan→TDD-first→verify); **caveman** → token/cost
compression on agent prompts/handoffs (never on code); **context-mode** (github.com/mksglu/context-mode,
~35k★) → keep large tool output out of agent context (SQLite/FTS retrieval) for the 91-repo scale;
**Impeccable** → output quality (done for generated frontends above; PAA's own dashboard is a follow-up).
Order shipped: Impeccable → Superpowers. caveman + context-mode remain backlog.

**Superpowers — config-driven process-skill system (2026-12-14).** Adopt the Superpowers pattern (a
composable skill library loaded on demand) into PAA, mirroring the agent registry. `SkillRegistry`
(`src/provengo/engine/skills/`) loads `skills/<id>/skill.yaml` + `skill.md` and validates; adding a
skill needs no engine change. 5 seed skills distilled faithfully from Superpowers (attributed):
brainstorming, writing-plans, test-driven-development, systematic-debugging,
verification-before-completion. `AgentDefinition.skills: [ids]` → `load_registry` composes the
declared skills into each agent's prompt (architect, qa, reviewer opt in). API `GET /api/v1/skills`;
`./skills` mounted ro. Proof: /skills returns 5; architect.system_prompt (5146 chars) contains every
skill marker while backend (no skills) is untouched; architect ran COMPLETED with the composed
prompt; 49/49 tests (5 new in `test_skills.py`). `40959c2` — behavioral TDD-first rewiring of the
codegen flow is a deferred follow-up (the Superpowers option-3 scope).

## Known limitations (honest)
- LangGraph msgpack warns on AgentResult deserialize ("blocked in future version") — works now; register serde later.
- Build/test runs in ephemeral hardened containers orchestrated by the host bridge: Go in
  golang:1.26-alpine (net off, offline host modcache mounted ro), Node in node:24-alpine (net
  granted only to dependency-fetching npm verbs). Both: read-only rootfs, non-root, mem/cpu/pids
  capped, no-new-privileges, --rm. SANDBOX_MODE=auto|host|container. No DinD in the app, by design.
- full-stack-pipeline app name: the `app` request field didn't propagate in the proof run (landed
  in the default `workspaces/fullstack-app`); workspace naming only, gates unaffected — minor fix TODO.
- MCP adapters not yet implemented (deferred by user; Phase 4 to resume — see phase4-backlog).
- project-change gate (item #5): generic build/test only for single-module Go. go.work multi-module
  and non-Go projects are reported "not verified" (diff still produced); wiring the project's own
  build_cmd/test_cmd (from #2 capability profile) is deferred. B3 (open a PR to a remote) deferred.
  NOTE: the full-stack-pipeline now DOES verify a Node/Next.js tier (install+build+vitest) alongside
  Go — but for GENERATED apps on the fixed house stack, not yet for arbitrary existing projects'
  own build_cmd/test_cmd. Generalizing per-project remains the open gap.
- Dart/Flutter (#6): language + libraries detected; Flutter framework is not separately flagged
  (avoids false positives on pure-Dart projects).
- Archive: covers the 21 registered project rows (the UI list). The mapper still probes the ~70
  directories under PROJECTS_ROOT that have no projects row (discovery scan). Archiving an arbitrary
  unregistered directory, or a "probe only registered projects" switch, is a follow-up.

## Blockers / pending authorizations
- External provider keys (OpenAI/Anthropic/Google) — enables Phase 2 real validation + Demo 2.
- Gemini CLI absent — documented unsupported.
- codex/claude host CLIs not reachable from app container — agent-runtime exec needs host bridge (deferred).

## Next steps
1. Generic build/test gate for multi-module (go.work) + non-Go projects, using each project's
   build_cmd/test_cmd from the capability profile (#2).
2. B3: open a pull request to a remote from an applied change (opt-in, human-gated).
3. DB connection pool tuning for hundreds of projects (see investigator-scale memory).
4. Next build candidate: CRM via the scaffold-from-zero flow.
5. Resume Phase 4 MCP adapters when the user un-defers them.
