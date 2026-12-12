# TASK-07 — Provider Evaluation Lab

**Phase:** 7
**Source:** prompt.txt §25, §16 (empirical routing), §29 (Phase 7)
**Depends on:** TASK-02, TASK-03, TASK-06

## Objective
Build the evaluation framework that submits equivalent engineering tasks to multiple
authorized providers, measures results, persists them, and feeds evidence-based routing.

## Scope (`evaluations/`)
- Submit comparable engineering tasks to multiple authorized providers with equal inputs,
  acceptance criteria, and execution budgets.
- Measure: functional correctness, compilation success, test success rate, architectural
  compliance, structured-output validity, latency, token consumption (when available),
  authorized monetary cost, resource utilization, correction cycles, human evaluation.
- Persist evaluation results in PostgreSQL.
- Comparison dimensions: provider, model, agent, task category, workflow, model config,
  agent config version.
- Feed actual results into routing-policy recommendations (§16 empirical path). No hardcoded
  subjective rankings.
- Record provider capability/execution-mode differences.
- Evaluation Lab dashboard wiring (links to TASK-05 module) with evidence-based routing recommendations.

## Acceptance criteria
- [ ] Equivalent tasks run across providers with comparable budgets/criteria.
- [ ] Results persisted and comparable across all dimensions.
- [ ] Evidence-based routing recommendations produced (no hardcoded rankings).
