# TASK-08 — Demonstration Workflows & Final Validation

**Phase:** 8
**Source:** prompt.txt §28, §30, §31, §32, §29 (Phase 8), §35
**Depends on:** TASK-03, TASK-04, TASK-05, TASK-06, TASK-07

## Objective
Deliver the two demonstration workflows, the developer-experience commands, and run the
full acceptance validation with real evidence.

## Scope — Demo 1: `software-engineering-pipeline` (§30)
Requirement: "small REST API in Go for managing tasks, PostgreSQL, Docker Compose, migrations,
OpenAPI, automated tests." Steps: receive → normalize spec → arch spec → API contracts →
DB schema → task graph → delegate to agents → concurrent independent tasks → generate code in
workspaces → compile → run tests → security review → code review → return issues → bounded
correction cycles → git diffs → human approval → consolidated docs → persist history.
- Uses REAL local model inference. Mocks only for unit tests.
- Do NOT claim success if generated app does not compile or pass acceptance tests.

## Scope — Demo 2: `multi-provider-architecture-review` (§31)
Requirement: event-driven transaction platform (Go + NATS JetStream + PostgreSQL). Submit same
approved spec independently to eligible OpenAI/Anthropic/Google → collect proposals → identify
differences/assumptions/failure scenarios → cross-provider review → validate claims (official
docs + deterministic tools) → consolidate → final ADR → human arbitration. Local Llama for
classification/summarization. Visibly distinguish: independent opinions / verified facts /
assumptions / experimental findings / unresolved disagreements / final human-approved decisions.

## Scope — Developer experience (§28)
Makefile targets: doctor, setup, up, down, restart, status, dev, logs, test, test-unit,
test-integration, test-e2e, lint, format, benchmark, demo, council, providers, agents,
backup, restore. `make doctor` validates env/deps/docker/db/model/providers/ports/config/
migrations/resources. No root for normal operation. Document all commands.

## Scope — Final validation (§32 acceptance checklist, §29 Phase 8)
Run the full §32 checklist. Review security boundaries (tests in `tests/security/`), validate
restart recovery and operational commands, document remaining limitations, produce final
implementation report.

## Constraints (§35)
Evidence-based only. Never fabricate test/benchmark/availability results. Never silently replace
required functionality with mocks. Don't mark acceptance criteria complete without validation evidence.

## Acceptance criteria
- [ ] Both demo workflows executed with real inference; generated code compiles + passes tests.
- [ ] Full §32 acceptance checklist validated with evidence.
- [ ] Operational commands documented and working.
- [ ] Security boundaries documented and tested.
- [ ] Final implementation report produced; limitations documented.
