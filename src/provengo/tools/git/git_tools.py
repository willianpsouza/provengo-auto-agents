"""Git inspection tools (§20). Read-only; safe argv (no shell interpolation)."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from provengo.tools.registry import NetworkPolicy, ToolRegistry, ToolSpec

WORKSPACES_ROOT = Path("/app/workspaces").resolve()


async def _git(repo: Path, *args: str, timeout: int = 30) -> dict[str, Any]:
    # Fixed argv; untrusted values passed as positional args only, never via shell.
    proc = await asyncio.create_subprocess_exec(
        "git", "-C", str(repo), *args,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        return {"ok": False, "error": "git timeout"}
    return {"ok": proc.returncode == 0, "code": proc.returncode,
            "stdout": out.decode(errors="replace"), "stderr": err.decode(errors="replace")}


def _repo(args: dict[str, Any]) -> Path:
    name = args.get("workspace", "")
    p = (WORKSPACES_ROOT / name).resolve()
    if not (p == WORKSPACES_ROOT or WORKSPACES_ROOT in p.parents):
        raise PermissionError("workspace escapes root")
    return p


def register_git_tools(reg: ToolRegistry) -> None:
    async def git_status(args: dict[str, Any]) -> dict[str, Any]:
        return await _git(_repo(args), "status", "--porcelain=v1")

    async def git_diff(args: dict[str, Any]) -> dict[str, Any]:
        extra = ["--stat"] if args.get("stat") else []
        return await _git(_repo(args), "diff", *extra)

    reg.register(ToolSpec(id="git_status", description="Workspace git status",
                          permissions=["git.read"], network=NetworkPolicy.NONE,
                          input_schema={"workspace": "str"}), git_status)
    reg.register(ToolSpec(id="git_diff", description="Workspace git diff",
                          permissions=["git.read"], network=NetworkPolicy.NONE,
                          input_schema={"workspace": "str", "stat": "bool"}), git_diff)
