# Evolving ProvengoAutoAgents with ProvengoAutoAgents (dogfooding)

This guide shows how to use the platform to improve the platform itself — safely.

## The boundary (read this first)

The platform **does not autonomously edit its own `src/provengo/` tree.** By design, a human
approval gate sits before any merge/deploy. Agents and the council produce **analysis and
proposals** (persisted as text artifacts); the software pipeline produces **buildable code in
an isolated workspace**. A human (you, or an assistant acting on your request) applies the
change to the repository, runs tests, and commits. Autonomous self-editing is intentionally
out of scope.

So "evolve the platform with the platform" means three layers:

| Layer | Tool | Output |
|-------|------|--------|
| Think / design / review | `engineering-council` | multi-provider proposals + consolidation |
| Prototype a buildable slice | `software-engineering-pipeline` | code in `workspaces/<name>/`, build+test green |
| Apply to the repo | **you** (human gate) | edit `src/` → `make test` → commit → PR |

## The self-evolution loop

**1. Ask the council for a design or a review** (llama + codex + anthropic, isolated, then a
neutral local arbiter consolidates):

```bash
curl -s -X POST http://127.0.0.1:8100/api/v1/workflows/engineering-council/execute \
  -H 'Content-Type: application/json' \
  -d '{"requirement":"How should we add rate-limiting to the FastAPI app without breaking TrustedHost? Give trade-offs.","auto_approve":true}'
```

Read the three proposals and the consolidation in the dashboard: **Executions → [id]**
(council proposals shown side-by-side) at <http://127.0.0.1:3100>.

**2. Prototype a buildable slice** (when the change is isolable code):

```bash
curl -s -X POST http://127.0.0.1:8100/api/v1/workflows/software-engineering-pipeline/execute \
  -H 'Content-Type: application/json' \
  -d '{"requirement":"<component spec>","auto_approve":true}'
# result lands in workspaces/<name>/ with go build + go test already passing
```

**3. Apply to the repo** (human gate):

```bash
# edit src/provengo/... by hand, guided by the proposal
make lint && make test        # must be green before committing
git checkout -b feature/<x>
git add -A && git commit -m "..."
git push origin feature/<x>
gh pr create
```

## Easiest real evolution: add an agent (no engine change)

Adding an agent requires **no engine change** — the registry loads `agent.yaml` + `system.md`.

```bash
mkdir -p agents/perf-auditor
```

`agents/perf-auditor/agent.yaml`:

```yaml
id: perf-auditor
name: Performance Auditor
version: 1.0.0
enabled: true
description: Audits bottlenecks and proposes optimizations.
model:
  provider: llama            # or codex / anthropic
  model: qwen2.5:14b
  temperature: 0.1
execution: {max_iterations: 6, timeout_seconds: 300, concurrency: 1}
tools: [read_source, inspect_diff]
workspace: {isolation: worktree, sandbox: true}
approval: {merge: required, deployment: required}
data_policy: {external_transmission: denied}
prompt: system.md
```

`agents/perf-auditor/system.md` holds the role's system prompt. Then:

```bash
make agents          # new agent appears
make up              # (or restart api) to reload the registry
```

Run it:

```bash
# CLI (console script inside the container)
docker compose exec api provengo run --agent-id perf-auditor \
  --requirement "Audit execution/__init__.py for hot paths."
# list agents / provider health:
docker compose exec api provengo agents
docker compose exec api provengo providers
```

## Other one-file extension points

- **New evaluation category** — `src/provengo/evaluations/__init__.py`: add an `EvalTask(...)`
  and append it to `DEFAULT_TASKS`; then `make evaluate`. Use `kind: "code_go"` (graded by
  `go vet` + `go test`) or `kind: "structured"` (JSON schema validation).
- **New provider** — add an adapter under `src/provengo/providers/` and register it in the
  gateway. This is the one extension that touches the engine.
- **New workflow** — add `src/provengo/workflows/<name>/` and a route in
  `src/provengo/api/main.py`.

## Always-on guardrails

- `make test` + `make lint` green before any commit.
- `make doctor` after host/config changes.
- Human approval before merge/deploy; the council's approval checkpoint is not a substitute.
- Secrets stay in `.env` (git-ignored); never commit them.
- Keep paid-API and external-data gates off unless you explicitly decide otherwise.
