"""Workspace + Git worktree management (§19). Isolated per-execution workspaces."""
from __future__ import annotations

import asyncio
from pathlib import Path

from provengo.observability.logging import get_logger

log = get_logger("workspace")


class WorkspaceManager:
    def __init__(self, root: str = "/app/workspaces") -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path:
        p = (self.root / name).resolve()
        if not (self.root in p.parents or p == self.root):
            raise PermissionError("workspace escapes root")
        return p

    def create(self, name: str) -> Path:
        """Create a plain isolated workspace dir (initialized as a git repo)."""
        p = self.path(name)
        p.mkdir(parents=True, exist_ok=True)
        if not (p / ".git").exists():
            import subprocess

            subprocess.run(["git", "-C", str(p), "init", "-q"], check=True)  # noqa: S603,S607
            subprocess.run(["git", "-C", str(p), "config", "user.email", "agent@provengo.local"],
                           check=True)  # noqa: S603,S607
            subprocess.run(["git", "-C", str(p), "config", "user.name", "Provengo Agent"],
                           check=True)  # noqa: S603,S607
        log.info("workspace.create", name=name, path=str(p))
        return p

    async def worktree(self, repo: str, branch: str, name: str) -> Path:
        """Add a git worktree off an existing repo for an independent task (§19)."""
        repo_path = self.path(repo)
        wt = self.path(name)
        proc = await asyncio.create_subprocess_exec(
            "git", "-C", str(repo_path), "worktree", "add", "-b", branch, str(wt),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        _, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"worktree add failed: {err.decode(errors='replace')}")
        log.info("workspace.worktree", repo=repo, branch=branch, path=str(wt))
        return wt
