"""Agent-runtime providers (§10): codex + claude via the host agent-bridge.

Thin adapters — all CLI exec + auth happens host-side in scripts/agent_bridge.py.
"""
from __future__ import annotations

import time

import httpx

from provengo.providers.base import (
    AgentProvider,
    AgentTaskRequest,
    AgentTaskResult,
    BillingMode,
    ChatUsage,
    HealthStatus,
)


class _BridgeClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    async def health(self) -> dict:
        async with httpx.AsyncClient(timeout=8.0) as c:
            r = await c.get(f"{self.base_url}/health")
            r.raise_for_status()
            return r.json()

    async def run(self, runtime: str, req: AgentTaskRequest) -> dict:
        payload = {"runtime": runtime, "prompt": req.prompt,
                   "model": req.model, "timeout": int(req.timeout_seconds),
                   "workspace": req.workspace, "write": req.write}
        async with httpx.AsyncClient(timeout=req.timeout_seconds + 15) as c:
            r = await c.post(f"{self.base_url}/run", json=payload,
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def sandbox(self, argv: list[str], workspace: str,
                      timeout: int = 300) -> dict:  # noqa: ASYNC109
        async with httpx.AsyncClient(timeout=timeout + 15) as c:
            r = await c.post(f"{self.base_url}/sandbox",
                             json={"argv": argv, "workspace": workspace, "timeout": timeout},
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def list_projects(self) -> dict:
        async with httpx.AsyncClient(timeout=10.0) as c:
            r = await c.get(f"{self.base_url}/projects",
                            headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def scan_project(self, project: str) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as c:
            r = await c.post(f"{self.base_url}/project/scan", json={"project": project},
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def project_runtime(self, project: str) -> dict:
        async with httpx.AsyncClient(timeout=20.0) as c:
            r = await c.post(f"{self.base_url}/project/runtime", json={"project": project},
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def project_virtue_artifact(self, project: str) -> dict:
        """Fetch an external virtue-tree.json artifact if the project has one (read-only)."""
        async with httpx.AsyncClient(timeout=15.0) as c:
            r = await c.post(f"{self.base_url}/project/virtue-artifact",
                             json={"project": project},
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def scaffold_project(self, name: str, stack: str = "empty") -> dict:
        """Create a new project directory under the bridge PROJECTS_ROOT (confined, write)."""
        async with httpx.AsyncClient(timeout=30.0) as c:
            r = await c.post(f"{self.base_url}/project/scaffold",
                             json={"name": name, "stack": stack},
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            if r.status_code == 400:
                raise ValueError(r.json().get("error", "invalid scaffold request"))
            r.raise_for_status()
            return r.json()

    async def run_on_project(self, runtime: str, prompt: str, project: str,
                             timeout: int = 420) -> dict:  # noqa: ASYNC109
        """Run codex/claude read-only with cwd = the project (onboarding, review)."""
        async with httpx.AsyncClient(timeout=timeout + 15) as c:
            r = await c.post(
                f"{self.base_url}/run",
                json={"runtime": runtime, "prompt": prompt, "project": project,
                      "timeout": timeout},
                headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            r.raise_for_status()
            return r.json()

    async def _post(self, path: str, body: dict, timeout_s: float = 600.0) -> dict:
        async with httpx.AsyncClient(timeout=timeout_s) as c:
            r = await c.post(f"{self.base_url}{path}", json=body,
                             headers={"X-Bridge-Token": self.token})
            if r.status_code == 401:
                raise PermissionError("agent-bridge rejected token")
            if r.status_code == 400:
                raise ValueError(r.json().get("error", "bad request"))
            r.raise_for_status()
            return r.json()

    async def clone_project(self, project: str, workspace: str, branch: str) -> dict:
        """Clone a project into a fresh writable workspace on a new branch (close-the-loop, §C1)."""
        return await self._post("/project/clone",
                                {"project": project, "workspace": workspace, "branch": branch})

    async def commit_diff(self, workspace: str, message: str, base_sha: str) -> dict:
        """Commit the agent's edits in the workspace clone and return the diff vs. the base."""
        return await self._post("/workspace/commit-diff",
                                {"workspace": workspace, "message": message, "base_sha": base_sha})

    async def land_branch(self, project: str, workspace: str, branch: str) -> dict:
        """B2 landing: fetch the proposed branch into the real project repo (local ref, no push)."""
        return await self._post("/project/land-branch",
                                {"project": project, "workspace": workspace, "branch": branch})


class _AgentRuntimeProvider(AgentProvider):
    billing_mode = BillingMode.SUBSCRIPTION  # subscription-backed, NOT paid API
    runtime: str

    def __init__(self, provider_id: str, runtime: str, client: _BridgeClient) -> None:
        self.id = provider_id
        self.runtime = runtime
        self._client = client

    async def health(self) -> HealthStatus:
        start = time.perf_counter()
        try:
            data = await self._client.health()
            available = bool(data.get("runtimes", {}).get(self.runtime))
            latency = (time.perf_counter() - start) * 1000
            return HealthStatus(
                healthy=available,
                detail="runtime available via bridge" if available
                else f"{self.runtime} CLI not found on host",
                latency_ms=latency,
            )
        except Exception as exc:  # noqa: BLE001
            return HealthStatus(healthy=False,
                                detail=f"agent-bridge unreachable: {type(exc).__name__}")

    async def run_task(self, request: AgentTaskRequest) -> AgentTaskResult:
        start = time.perf_counter()
        out = await self._client.run(self.runtime, request)
        u = out.get("usage") or {}
        return AgentTaskResult(
            text=out.get("text", ""),
            provider_id=self.id,
            runtime=self.runtime,
            session_id=out.get("session_id"),
            usage=ChatUsage(prompt_tokens=u.get("prompt_tokens"),
                            completion_tokens=u.get("completion_tokens"),
                            total_tokens=u.get("total_tokens")),
            latency_ms=(time.perf_counter() - start) * 1000,
            exit_code=int(out.get("exit_code", 0)),
        )


def bridge_client(bridge_url: str, token: str) -> _BridgeClient:
    return _BridgeClient(bridge_url, token)


def build_codex_provider(bridge_url: str, token: str) -> _AgentRuntimeProvider:
    return _AgentRuntimeProvider("codex", "codex", _BridgeClient(bridge_url, token))


def build_claude_provider(bridge_url: str, token: str) -> _AgentRuntimeProvider:
    return _AgentRuntimeProvider("anthropic", "claude", _BridgeClient(bridge_url, token))
