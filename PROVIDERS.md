# PROVIDERS.md

Billing modes: local · subscription · api_billed · human_operated · unsupported.

| Provider | Kind | Billing mode | Status (2026-12-12) |
|----------|------|--------------|---------------------|
| llama (Ollama) | model | local | ✅ active — primary. Models: qwen2.5:14b (default), qwen3.6, gemma4, qwen2.5vl:7b, nomic-embed-text |
| openai | model | api_billed | ⬜ adapter stubbed; no key → unregistered. Gated by ALLOW_PAID_API |
| anthropic | model | api_billed | ⬜ adapter stubbed; no key → unregistered |
| google (gemini) | model | api_billed | ⬜ adapter stubbed; no key → unregistered |
| codex (codex CLI) | agent | subscription | ✅ adapter + host bridge built; registered as `codex`. `codex exec --json` validated on host. Activate: `make agent-bridge` |
| anthropic (claude CLI) | agent | subscription | ✅ adapter + host bridge built; registered as `anthropic`. `claude -p --output-format json` validated. Activate: `make agent-bridge` |
| gemini CLI | agent | unsupported | ❌ not installed |
| antigravity | agent | unsupported | ❌ not installed |

## Capability notes (§9)
Local models are NOT assumed to support native tool-calling / JSON schema / long context.
Ollama structured output used via `format` where the model supports it; outputs validated
against explicit schemas with bounded correction attempts.

## Agent-runtime providers (codex / anthropic) — host agent-bridge
Subscription CLIs can't run inside the app container, and their credentials must stay on
the host. `scripts/agent_bridge.py` runs on the host (stdlib, py3.9), execs the CLIs, and
exposes a token-gated HTTP endpoint the container calls via `host.docker.internal:8765`.

Activate:
1. `.env`: set a shared secret `AGENT_BRIDGE_TOKEN=<secret>` (same value used by the bridge).
2. Start the bridge on the host: `make agent-bridge` (or `! python3 scripts/agent_bridge.py`).
3. `docker compose up -d api` to load the token → `codex` + `anthropic` register.
Dispatch: agents `codex-engineer` (provider=codex) and `claude-architect` (provider=anthropic).

Security: token-gated; credentials never enter the container or reach any agent; no API
billing (subscription only). Keep the port off untrusted networks.

## Enabling external API model providers
1. Put key(s) in `.env` (OPENAI_API_KEY / ANTHROPIC_API_KEY / GOOGLE_API_KEY).
2. Set `ALLOW_PAID_API=true` to authorize billed calls.
3. Set `ALLOW_EXTERNAL_DATA=true` only when sending local data is intended.
