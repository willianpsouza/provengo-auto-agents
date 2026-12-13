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

## ADR-0004 — Event-driven project investigation (NATS probe framework)
**Context:** the Projects plane needs ground truth per local project under `~/Programas`:
stack/technologies, running state, libraries, docker usage, README description, git (is-repo,
remote, **private?**), and tests+coverage. Computing it on the request path (the bridge)
couples slow docker/FS/git work to requests and stresses the service. Many of these activities
share one shape: read-only host inspection of a project → one structured fact.
**Decision:** a Go **probe framework**, decoupled over **NATS** (new, local-only container on a
**non-colliding port — 4222 is provengopay's NATS, so PAA uses 4232**; never touch theirs).
- **mapper** — cyclic, self-reloading (same model as `scripts/bridge_supervisor.go`): scans
  `~/Programas`, publishes `paa.project.discovered {name,path}` and periodic `paa.project.refresh`.
- **probes** — one concern each, read-only host: `tech`, `runtime` (`docker compose ps`), `libs`,
  `docker`, `readme`, `git` (is-repo, remote, visibility/private via `gh repo view --json
  visibility` on the host's own auth — metadata only, never uploads source), `tests` (presence +
  any committed coverage artifact; does NOT run tests). Each subscribes to discovered/refresh,
  does its one job, publishes `paa.project.fact.<kind> {project,data,ts,source}`. **Probes never
  write the DB.**
- **sink** — the single DB writer, and the one component that touches Postgres for facts. It is
  an **in-process NATS consumer on the PAA API** (`src/provengo/sink`): subscribes
  `paa.project.fact.*` in queue group `sink`, validates, and persists through PAA's data layer on
  a **pooled** connection (one owner of Postgres: `project_facts` + projection onto `projects`).
  The broker absorbs bursts (backpressure); Postgres sees one writer, not N. Keeping the sink in
  the API — not in the Go `investigatord` — means one language owns the schema, there is no HTTP
  write hop, and a persistent pool replaces connect-per-fact (the ceiling at hundreds of
  projects). `investigatord` is therefore read-only: mapper + probes, never a DB client.
- One contract `probe(project) -> fact{kind,data}`; adding a probe needs no change to the others
  (mirrors PAA's config-driven agent roster and the Virtue Tree judge/worker guardians).
- **Virtue Tree link:** guardian-probes (tests+coverage, operational limits) produce facts the
  sink can route into the tree `recompute` → branch health becomes **measured, not heuristic**.
  v1 ships the state probes and surfaces tests presence as a fact; wiring facts → tree recompute
  (so the tree "already tells us" about tests+coverage automatically) is v2.
**Consequences:** read-only, local-first; honors "never touch unrelated host containers" (reads
provengopay status, never mutates). New infra: a NATS container (off 4222) + a Go module
(`investigator/`). Single-writer keeps schema/consistency in one place. Probes split into their
own processes later with no code change — they are already decoupled by subject.
