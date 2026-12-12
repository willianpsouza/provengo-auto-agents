# ARCHITECTURE.md

Layered architecture (§4) with clean Python packaging under `src/provengo/`.

## Package layout (deviation from §27, documented)
Reference §27 shows top-level dirs (agents/, engine/, ...). We use `src/provengo/<plane>`
for an importable, testable Python package; `agents/`, `infrastructure/`, `tests/`, etc. stay
at repo root. Rationale: clean packaging + editable install, no namespace clashes.

## Planes → modules
| Plane | Module |
|-------|--------|
| Management | `api/`, `cli/` |
| Control | `engine/{orchestration,scheduler,state,registry,routing,execution}` |
| Inference | `providers/{base,openai,anthropic,google,llama,gateway}` |
| Execution | `engine/execution`, `tools/`, `workspaces/` (worktrees + sandboxes) |
| Communication | internal events (NATS JetStream optional, deferred) |
| Persistence | `persistence/{repositories,migrations,checkpoints}` → PostgreSQL |
| Observability | `observability/{logging,metrics,tracing}` |

## Key contracts
- **Providers**: `BaseProvider` → `ModelProvider` (chat/stream) vs agent runtimes. Each
  declares `BillingMode` + `Capabilities`. Gateway registers them; engine never imports a
  concrete provider (dependency inversion, §5).
- **State**: `ExecutionState` TypedDict with explicit reducers for concurrent LangGraph
  fan-in; large artifacts referenced by id/path/sha256, kept out of state (§17).
- **Agents**: config-driven (`agent.yaml` + `system.md`), validated via Pydantic before
  registration (§11).
- **Checkpointing**: `AsyncPostgresSaver` → restart recovery + resumption (§13).

---

## ADR-0001 — Containerize the Python app (no host Python/uv)
**Context:** host Python is 3.9.6; LangGraph needs ≥3.11. §6 prefers native dev.
**Decision:** run the whole app in a Python 3.12 Docker image (uv-managed). Postgres in
Docker. Ollama stays native on host, reached via `host.docker.internal:11434`.
**Consequences:** preserves Apple Silicon inference accel; zero host mutation; reproducible.
Trade-off: host-installed agent CLIs (codex/claude) are not directly reachable from the
container — agent-runtime exec needs a host bridge (deferred). Verified container→host
Ollama reachability (exit=0).

## ADR-0002 — Local Llama is primary; externals opt-in and gated
**Context:** no external API keys; consumer subs ≠ API credits (§8).
**Decision:** register local Llama always. External model providers register only when a key
is present; otherwise unsupported. Paid API blocked unless `ALLOW_PAID_API=true`; external
data blocked unless `ALLOW_EXTERNAL_DATA=true`. No silent fallback local→external.
**Consequences:** safe-by-default; full local slice works with no credentials.

## ADR-0003 — Non-colliding ports + localhost binding
**Context:** host runs provengopay/nfse on 5432/5433/6379/4222/3000/809x.
**Decision:** Postgres 5442, API 8100, dashboard 3100; bind 127.0.0.1 only; FastAPI
TrustedHost middleware against DNS-rebinding (§21).
