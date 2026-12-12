# TASK-03 — Multi-Agent Orchestration

**Phase:** 3
**Source:** prompt.txt §11, §12, §13, §14, §15, §29 (Phase 3)
**Depends on:** TASK-02

## Objective
Build the configuration-driven agent registry, the 12 specialized agents, the LangGraph
workflow engine with orchestration strategies, and the engineering-council workflow.

## Scope
- Agent registry (`engine/registry/`): config-driven, `agent.yaml` + `system.md` per agent.
  Full definition fields (§11): id/name/desc/version/responsibilities, model+runtime,
  temperature, context/output budgets, max time/iterations, allowed tools, input/output
  schemas, retry/concurrency/workspace policy, approval reqs, resource limits, data policy, enabled.
  Validate before registration; version configs; record config used per execution.
- Implement 12 agents (§12): supervisor, architect, backend, frontend, database, security,
  sre, qa, reviewer, writer, researcher, performance. All produce structured validated output.
- Workflow engine (§13): LangGraph StateGraph — sequential, conditional routing, parallel,
  fan-out/fan-in, supervisor-worker, handoffs, hierarchical subgraphs, review/correction loops,
  human approval checkpoints, provider fallback, bounded dynamic task generation.
  - Execution states: PENDING/RUNNING/WAITING/AWAITING_APPROVAL/RETRYING/COMPLETED/FAILED/CANCELLED.
  - Interruption, resumption, restart recovery, cancellation, timeout, retry, history, replay.
  - Loop prevention via iteration + time budgets. Idempotency on side effects.
- Orchestration strategies (§14): single agent, sequential pipeline, parallel council,
  cross-model review, debate, consensus, local-first, provider fallback, human arbitration,
  deterministic validation. Agreement ≠ correctness.
- `engineering-council` workflow (§15): normalize → classify (local) → sensitivity → authz check →
  independent distribution → collect → agree/disagree → cross-review → evidence → deterministic
  validation → consolidate → ADR → human arbitration → persist. Independent analyses isolated to
  reduce premature convergence.

## Acceptance criteria
- [ ] Multiple specialized agents participate in one workflow.
- [ ] Agent configs loaded from YAML + Markdown; outputs schema-validated.
- [ ] Parallel execution demonstrated where supported.
- [ ] Workflow survives application restart; failed ops recover; cancellation works.
- [ ] Human approvals enforced; bounded correction loops functional.
