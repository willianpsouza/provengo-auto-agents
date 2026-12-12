"""Filesystem tools (§20). Confined to approved roots; path-traversal guarded."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from provengo.tools.registry import NetworkPolicy, ToolRegistry, ToolSpec

# Approved roots. WORKSPACES is writable; SOURCE is read-only reference.
WORKSPACES_ROOT = Path(os.environ.get("PROVENGO_WORKSPACES", "/app/workspaces")).resolve()
SOURCE_ROOT = Path(os.environ.get("PROVENGO_SOURCE", "/app/src")).resolve()


def _resolve_within(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    if not (p == root or root in p.parents):
        raise PermissionError(f"path escapes approved root: {rel}")
    return p


def register_fs_tools(reg: ToolRegistry) -> None:
    async def read_source(args: dict[str, Any]) -> dict[str, Any]:
        root = WORKSPACES_ROOT if args.get("scope") == "workspace" else SOURCE_ROOT
        p = _resolve_within(root, args["path"])
        if not p.is_file():
            return {"ok": False, "error": "not a file"}
        text = p.read_text(errors="replace")[: args.get("max_bytes", 20000)]
        return {"ok": True, "path": str(p), "content": text}

    async def write_workspace(args: dict[str, Any]) -> dict[str, Any]:
        p = _resolve_within(WORKSPACES_ROOT, args["path"])
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(args["content"])
        return {"ok": True, "path": str(p), "bytes": len(args["content"])}

    async def search_source(args: dict[str, Any]) -> dict[str, Any]:
        root = WORKSPACES_ROOT if args.get("scope") == "workspace" else SOURCE_ROOT
        needle = args["query"]
        hits: list[dict[str, Any]] = []
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in {".py", ".go", ".md", ".sql", ".yaml", ".ts"}:
                try:
                    for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
                        if needle in line:
                            hits.append({"path": str(f.relative_to(root)), "line": i,
                                         "text": line.strip()[:200]})
                            if len(hits) >= args.get("limit", 50):
                                return {"ok": True, "hits": hits}
                except Exception:  # noqa: BLE001, S112
                    continue
        return {"ok": True, "hits": hits}

    reg.register(ToolSpec(id="read_source", description="Read an approved file",
                          permissions=["fs.read"], network=NetworkPolicy.NONE,
                          input_schema={"path": "str", "scope": "source|workspace"}),
                 read_source)
    reg.register(ToolSpec(id="write_workspace", description="Write a workspace file",
                          permissions=["fs.write"], network=NetworkPolicy.NONE,
                          input_schema={"path": "str", "content": "str"}),
                 write_workspace)
    reg.register(ToolSpec(id="search_source", description="Search approved sources",
                          permissions=["fs.read"], network=NetworkPolicy.NONE,
                          input_schema={"query": "str", "scope": "source|workspace"}),
                 search_source)
