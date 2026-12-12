# ProvengoAutoAgents — Task Breakdown

Derived from `prompt.txt` (2259 lines). Each task maps to an implementation phase (§29).
Complete and validate each before dependents. Prioritize a working vertical slice.

| Task | Phase | Title | Depends on |
|------|-------|-------|-----------|
| [TASK-00](TASK-00-environment-discovery.md) | 0 | Environment Discovery & Project Init | — |
| [TASK-01](TASK-01-core-foundation.md) | 1 | Core Foundation (UV, Postgres, LangGraph, Llama) | 00 |
| [TASK-02](TASK-02-multi-provider-integration.md) | 2 | Multi-Provider Integration & Gateway | 01 |
| [TASK-03](TASK-03-multi-agent-orchestration.md) | 3 | Multi-Agent Orchestration + Council | 02 |
| [TASK-04](TASK-04-engineering-execution.md) | 4 | Engineering Execution (Workspaces/Tools/Sandbox/MCP) | 03 |
| [TASK-05](TASK-05-api-and-dashboard.md) | 5 | Management API & Dashboard | 03, 04 |
| [TASK-06](TASK-06-reliability-observability.md) | 6 | Reliability & Observability | 01, 03 |
| [TASK-07](TASK-07-evaluation-lab.md) | 7 | Provider Evaluation Lab | 02, 03, 06 |
| [TASK-08](TASK-08-demos-and-final-validation.md) | 8 | Demo Workflows & Final Validation | 03,04,05,06,07 |

## Dependency flow
```
00 → 01 → 02 → 03 ─┬→ 04 ─┬→ 05 ─┐
                   ├→ 06 ─┴→ 07 ─┼→ 08
                   └──────────────┘
```

## Cross-cutting (apply to every task)
- Local-first; external telemetry off by default.
- Never fabricate test/benchmark/provider-availability results.
- No paid API billing or external data transmission without explicit authorization.
- Human approval gates on destructive/publish/merge/deploy actions.
- IMPLEMENTATION_STATUS.md = authoritative progress record.
