"""Restricted command execution (§19).

Default backend runs a command as a non-root, cwd-confined, time-limited subprocess with a
minimal environment and NO shell (fixed argv). This is the in-container backend.

LIMITATION: the app container has network and is not a hard security boundary. True
network-off, cgroup-limited isolation requires a HOST-side Docker executor (not
Docker-in-Docker — the app deliberately has no Docker socket, per SECURITY.md). That
executor is a Phase 4 follow-up; the contract below is backend-agnostic so it drops in
without engine changes.
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

from pydantic import BaseModel

from provengo.observability.logging import get_logger

log = get_logger("sandbox")

_ALLOWED_BINARIES = {"go", "gofmt", "python", "python3", "pytest", "ruff", "sh", "ls", "cat", "echo"}


class SandboxResult(BaseModel):
    ok: bool
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


class SandboxRunner:
    def __init__(self, workspaces_root: str = "/app/workspaces") -> None:
        self.root = Path(workspaces_root).resolve()

    async def run(
        self, argv: list[str], *, workspace: str, timeout_seconds: int = 120
    ) -> SandboxResult:
        if not argv or argv[0] not in _ALLOWED_BINARIES:
            raise PermissionError(f"binary not allowed in sandbox: {argv[:1]}")
        cwd = (self.root / workspace).resolve()
        if not (cwd == self.root or self.root in cwd.parents):
            raise PermissionError("workspace escapes root")
        cwd.mkdir(parents=True, exist_ok=True)
        # Minimal env; no secrets passed through.
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(cwd),
               "GOFLAGS": "-mod=mod", "GOCACHE": str(cwd / ".gocache")}
        log.info("sandbox.run", argv=argv, workspace=workspace, timeout=timeout_seconds)
        proc = await asyncio.create_subprocess_exec(
            *argv, cwd=str(cwd), env=env,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True,  # isolate signal group
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        except TimeoutError:
            try:
                os.killpg(proc.pid, 9)
            except ProcessLookupError:
                pass
            return SandboxResult(ok=False, exit_code=-1, stdout="", stderr="timeout",
                                 timed_out=True)
        return SandboxResult(
            ok=proc.returncode == 0, exit_code=proc.returncode or 0,
            stdout=out.decode(errors="replace")[:20000],
            stderr=err.decode(errors="replace")[:20000],
        )
