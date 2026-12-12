# ENVIRONMENT.md — Phase 0 Discovery

Date: 2026-12-12. Host: Apple Silicon MacBook Pro. Read-only discovery.

## Hardware & OS
| Item | Value |
|------|-------|
| OS | macOS 26.7.3 (build 25G342) |
| Arch | arm64 |
| CPU | Apple M5 Pro, 18 cores |
| Memory | 48 GiB unified |
| Disk free | 260 GiB |
| Memory pressure | 82% free |

## Toolchain
| Tool | Version | Notes |
|------|---------|-------|
| git | 2.54.0 | |
| node | v26.0.0 | dashboard-ready |
| go | 1.26.3 darwin/arm64 | Demo 1 target |
| brew | 7.0.13 | |
| docker | 29.6.1 | running |
| docker compose | v5.3.0 | |
| ollama | 0.40.19 | local inference |
| python3 (host) | 3.9.6 | too old; NOT used — app containerized |
| uv | not installed | NOT needed — provided in app image |
| psql / redis-cli / nats CLI | absent | containers used instead |
| codex CLI | present (`~/.local/bin/codex`, auth.json present) | subscription agent runtime |
| claude CLI | present (`~/.local/bin/claude`) | subscription agent runtime |
| gemini CLI / antigravity | absent | documented unsupported |

## Local models (Ollama @ :11434) — container-reachable via host.docker.internal (verified)
| Model | Size |
|-------|------|
| qwen3.6:latest | 23 GB |
| qwen2.5:14b | 9.0 GB (platform default) |
| qwen2.5vl:7b | 6.0 GB |
| gemma4:latest | 9.6 GB |
| Gemma-3-Gaia-PT-BR-4b-it | 7.8 GB |
| deepseek-ocr:latest | 6.7 GB |
| nomic-embed-text:latest | 274 MB (embeddings) |

## External provider API keys
OPENAI / ANTHROPIC / GOOGLE / GEMINI: **all unset** (env, shell rc, no .env). External
model providers therefore start in unvalidated/unsupported mode. No paid billing possible.

## Docker — pre-existing workload (DO NOT TOUCH)
Running (5 days): `provengopay-*` (14 containers), `nfse-pg`, `nfse-nats`.
Docker VM: 18 CPUs, ~8 GB RAM allocated.

### Occupied host ports (avoided by this platform)
3000, 4222, 4223, 5432, 5433, 6379, 8088, 8090, 8091, 8092, 11434 (ollama, reused).

### This platform's ports (collision-free)
| Service | Host port |
|---------|-----------|
| Postgres | 5442 (127.0.0.1 only) |
| API | 8100 (127.0.0.1 only) |
| Dashboard (Phase 5) | 3100 |

## Key constraints
- Docker VM 8 GB RAM limits code-exec sandbox density (infra is fine).
- No external API keys → external-provider validation + Demo 2 deferred.
- Host Python 3.9 unusable for LangGraph → full containerization (ADR-0001).
