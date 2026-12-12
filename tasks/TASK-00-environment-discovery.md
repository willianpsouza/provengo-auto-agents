# TASK-00 — Environment Discovery & Project Initialization

**Phase:** 0
**Source:** prompt.txt §2, §3, §27, §29 (Phase 0), §36
**Depends on:** none (entry point)

## Objective
Inspect the existing MacBook Pro (Apple Silicon) workstation, document findings, and
initialize the project skeleton without disturbing unrelated installations.

## Scope
- Verify filesystem access to `/Users/willian_pires/Programas/`.
- Create/inspect `/Users/willian_pires/Programas/ProvengoAutoAgents`. Never overwrite existing files.
- Comprehensive environment discovery (read-only):
  - macOS version, Apple Silicon model, CPU arch, cores, unified memory, disk, memory pressure.
  - Docker + Compose versions; existing containers, networks, volumes, resource allocation.
  - Homebrew, Python versions, UV, Go, Node.js, Git versions.
  - Existing PostgreSQL / Redis / NATS installs.
  - Local inference runtimes: Ollama, llama.cpp, LM Studio, MLX, OpenAI-compatible endpoints.
  - Installed AI models, available inference endpoints.
  - Agent CLIs/SDKs: OpenAI Codex, Claude Code, Gemini CLI, Google Antigravity equivalent.
  - Auth status where officially discoverable. Occupied TCP ports. Running dev services.
- Verify current official docs before choosing integration methods.

## Deliverables
- `ENVIRONMENT.md` — all discovery findings.
- Initial implementation plan document.
- Git repository initialized (no remote).
- Baseline docs: `README.md`, `AGENTS.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_STATUS.md`,
  `SECURITY.md`, `ROADMAP.md`, `CHANGELOG.md`, `PROVIDERS.md`.
- Config files: `.gitignore`, `.dockerignore`, `.env.example`, editor config.
- Reference project tree (§27) scaffolded.

## Constraints / authorization
- Read-only discovery only. Reuse existing installs; do not reinstall functioning components.
- Do not download large models, modify unrelated repos/containers, or publish to remote.
- If filesystem inaccessible, report explicitly — do NOT claim init succeeded.

## Acceptance criteria
- [ ] Project exists at requested path; Git initialized.
- [ ] Existing workstation infrastructure preserved.
- [ ] Environment discovery documented in ENVIRONMENT.md.
- [ ] Implementation plan generated; IMPLEMENTATION_STATUS.md established as authoritative record.
