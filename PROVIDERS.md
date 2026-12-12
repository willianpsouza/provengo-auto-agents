# PROVIDERS.md

Billing modes: local · subscription · api_billed · human_operated · unsupported.

| Provider | Kind | Billing mode | Status (2026-12-12) |
|----------|------|--------------|---------------------|
| llama (Ollama) | model | local | ✅ active — primary. Models: qwen2.5:14b (default), qwen3.6, gemma4, qwen2.5vl:7b, nomic-embed-text |
| openai | model | api_billed | ⬜ adapter stubbed; no key → unregistered. Gated by ALLOW_PAID_API |
| anthropic | model | api_billed | ⬜ adapter stubbed; no key → unregistered |
| google (gemini) | model | api_billed | ⬜ adapter stubbed; no key → unregistered |
| codex CLI | agent | subscription | 🟡 installed + auth.json present; host-only exec (container bridge pending) |
| claude CLI | agent | subscription | 🟡 installed; host-only exec (container bridge pending) |
| gemini CLI | agent | unsupported | ❌ not installed |
| antigravity | agent | unsupported | ❌ not installed |

## Capability notes (§9)
Local models are NOT assumed to support native tool-calling / JSON schema / long context.
Ollama structured output used via `format` where the model supports it; outputs validated
against explicit schemas with bounded correction attempts.

## Enabling external providers
1. Put key(s) in `.env` (OPENAI_API_KEY / ANTHROPIC_API_KEY / GOOGLE_API_KEY).
2. Set `ALLOW_PAID_API=true` to authorize billed calls.
3. Set `ALLOW_EXTERNAL_DATA=true` only when sending local data is intended.
