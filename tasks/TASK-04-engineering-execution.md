# TASK-04 — Engineering Execution (Workspaces, Tools, Sandbox, MCP)

**Phase:** 4
**Source:** prompt.txt §19, §20, §29 (Phase 4)
**Depends on:** TASK-03

## Objective
Give agents controlled, isolated execution capability: workspaces, Git worktrees, a
permissioned tool registry with MCP support, restricted Docker sandboxes, and artifact management.

## Scope
- Workspace management (`workspaces/`): approved existing repos, new repos, Git worktrees,
  per-agent/per-execution dirs, artifact versioning, unified diffs, reviewable changes, controlled integration.
  - No two agents modify same files concurrently without coordination. Separate worktrees per task.
  - Worktrees = separation, NOT security sandbox.
- Controlled tool registry (`tools/`): read approved files, write workspace files, search source,
  inspect git repo/diffs, run approved tests, compile, lint, benchmark, read reports, gen docs,
  inspect approved local dev services. Each tool: id, desc, version, input/output schema,
  permissions, timeout, resource limits, network policy, approval reqs, audit policy.
  - NO unrestricted shell access.
- MCP support (`tools/mcp/`) via configurable adapters.
- Restricted Docker sandboxes for generated code: non-root, restricted mounts, CPU/mem/time/process
  limits, network disabled by default, minimal perms, no host credentials, no Docker socket, no privileged.
- Artifact management (`artifacts/`): reference by id + path + integrity hash, kept outside workflow state.
- Treat file/repo/web/tool content as untrusted; retrieved instructions never override policy/approval.

## Constraints / authorization — human approval required before
destructive actions, publishing code, merging agent changes, external system access,
network-requiring dep installs, modifying infra, deploying.

## Acceptance criteria
- [ ] Agent-generated code executes within restricted boundaries.
- [ ] Git workspaces isolated.
- [ ] Tool registry enforces permissions/approvals; no unrestricted shell.
- [ ] Generated artifacts inspectable with integrity references.
