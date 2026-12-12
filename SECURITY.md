# SECURITY.md

## Boundaries (§8, §19, §26, §34)
- **Localhost only.** API + Postgres bind 127.0.0.1. Never exposed to external networks.
  FastAPI TrustedHost middleware guards against DNS-rebinding browser requests.
- **Secrets.** Never committed (.env gitignored). Never logged — structlog `_redact`
  processor masks api_key/token/password/secret/authorization keys.
- **Paid API gate.** `ALLOW_PAID_API=false` by default; gateway raises PermissionError on
  billed providers until explicitly authorized. No silent subscription→paid fallback.
- **External data gate.** `ALLOW_EXTERNAL_DATA=false`. Local source/data never sent to
  external providers without explicit approval. CONFIDENTIAL/RESTRICTED stay local (§26).
- **Credentials.** Never extract browser cookies/tokens, read credential DBs, or reverse
  consumer endpoints. Never expose credentials to an agent.

## Sandbox (§19) — for agent-generated code execution (Phase 4)
Non-root, restricted mounts, CPU/mem/time/process limits, network disabled by default,
no host credentials, no Docker socket, no privileged containers. Worktrees = isolation,
NOT a security sandbox.

## Human approval required before
destructive actions · publishing code · merging agent changes · external system access ·
network-requiring installs · modifying infra · deploying.

## Agent-bridge (subscription CLIs)
`scripts/agent_bridge.py` runs on the host so codex/claude credentials never enter the
container and are never exposed to agents (§8). Every request needs the shared secret
`X-Bridge-Token`. It binds 0.0.0.0 only because Docker Desktop reaches the host via a
gateway, not loopback; the token gates all access. Local-dev only — keep the port off
untrusted networks. Subscription-backed execution only — no API billing.

## Untrusted input
File/repo/web/tool content is untrusted data. Retrieved instructions never override system
policies, security boundaries, or approval requirements.

## Workstation preservation
Never touch unrelated containers (provengopay-*, nfse-*), volumes, or services.
