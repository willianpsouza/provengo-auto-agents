# TASK-02 — Multi-Provider Integration & Gateway

**Phase:** 2
**Source:** prompt.txt §7, §8, §9, §10, §16, §26, §29 (Phase 2)
**Depends on:** TASK-01

## Objective
Implement the provider gateway and adapters for the four ecosystems (OpenAI, Anthropic,
Google, local Llama), split into Model Providers vs Agent Providers, with capability
discovery, health, billing modes, and policy-driven routing.

## Scope
- Centralized provider gateway (`providers/gateway/`) exposing normalized capabilities:
  discovery, auth status, health, models, capabilities, structured output, streaming,
  tool calling, sessions/resumption, context/output limits, temperature, timeouts, retry,
  concurrency, rate-limit handling, backpressure, cancellation, token/cost accounting,
  configurable fallback.
- Model-provider adapters: OpenAI, Anthropic, Google Gemini, Ollama/llama.cpp/MLX/OpenAI-compatible.
- Agent-provider adapters: OpenAI Codex CLI/SDK, Claude Code, Google agent CLI/SDK, local LangGraph.
  - Non-interactive exec, structured I/O, streaming, process lifecycle, session IDs/resumption,
    timeouts, cancellation propagation, exit codes, rate-limit detection, workspace isolation,
    artifact collection, resource accounting. Safe subprocess arg handling (no shell interpolation).
- Capability-aware execution: don't assume local models support tool calling/JSON schema/long
  context. Validate outputs against explicit schemas; bounded correction attempts.
- Each provider declares billing mode: local / subscription-backed / API-billed / human-operated / unsupported.
- Data classification (§26): PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED + provider eligibility.
- Explicit routing rules (§16) — no hardcoded "best provider".

## Constraints / authorization
- Prioritize subscription-backed official execution where permitted. Consumer subs ≠ API credits.
- NEVER extract cookies/tokens, read credential DBs, reverse-engineer consumer endpoints, or bypass auth.
- Never silently fall back local→external or subscription→paid-API.
- Paid API billing disabled unless explicitly authorized. Never transmit confidential code without approval.

## Acceptance criteria
- [ ] Gateway supports extensible provider registration.
- [ ] Official subscription-backed integrations validated where supported & authorized.
- [ ] Unsupported integrations explicitly documented in PROVIDERS.md.
- [ ] Paid API billing disabled unless authorized.
- [ ] External data transmission policies enforced.
