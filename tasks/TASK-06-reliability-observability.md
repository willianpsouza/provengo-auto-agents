# TASK-06 — Reliability & Observability

**Phase:** 6
**Source:** prompt.txt §23, §24, §29 (Phase 6)
**Depends on:** TASK-03, TASK-01

## Objective
Full observability stack, benchmark local inference, and validate reliability guarantees
(recovery, cancellation, retry, idempotency, concurrency limits).

## Scope — Observability (`observability/`)
- Correlated structured JSON logs; every event carries timestamp, correlation/execution/
  workflow/agent/provider/model/task IDs, event type, duration, status.
- Metrics (§23): workflow/agent/provider/model durations+latency, TTFT, tokens/sec, concurrent
  execs, active agents, queue depth, retries, error rate, tool duration, token consumption,
  checkpoint persist duration, approval wait, sandbox duration, authorized cost.
- OpenTelemetry instrumentation. Optional local Prometheus + Grafana profiles. Optional LangSmith.
- External tracing/telemetry disabled by default. Never log credentials/tokens/sensitive
  prompts/full confidential files.

## Scope — Performance (`benchmarks/`)
- Async I/O, bounded worker pools, per-provider + per-model semaphores, backpressure,
  context/output budgets, configurable concurrency, cancellation, timeouts, queue limits, monitoring.
- Benchmark local model at 1 / 2 / 4 concurrent requests (resources permitting). Measure TTFT,
  latency, tokens/sec, throughput, CPU, memory, pressure, failure rate, context impact, parallel efficiency.
- Do not raise concurrency when measurements show resource pressure/throughput degradation.
- Determine operational limits from actual measurements. Document in `benchmarks/LOCAL_INFERENCE.md`.

## Scope — Reliability validation
Test checkpoint persistence, restart recovery, cancellation, retry policies, idempotency,
concurrency limits.

## Acceptance criteria
- [ ] Workflow execution survives application restart; failed ops recover; cancellation operational.
- [ ] Model performance measured and documented.
- [ ] External telemetry disabled by default.
- [ ] Concurrency limits validated by measurement.
