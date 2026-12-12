"""Controlled tool registry (§20). Schema'd, permissioned, audited. No raw shell."""
from __future__ import annotations

import enum
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, Field

from provengo.observability.logging import get_logger

log = get_logger("tools")


class NetworkPolicy(str, enum.Enum):
    NONE = "none"
    LOCAL = "local"


class ToolSpec(BaseModel):
    id: str
    description: str
    version: str = "1.0.0"
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    permissions: list[str] = Field(default_factory=list)
    timeout_seconds: int = 60
    network: NetworkPolicy = NetworkPolicy.NONE
    approval_required: bool = False
    audit: bool = True


ToolFn = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


class Tool(BaseModel):
    spec: ToolSpec
    fn: ToolFn

    model_config = {"arbitrary_types_allowed": True}


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, spec: ToolSpec, fn: ToolFn) -> None:
        self._tools[spec.id] = Tool(spec=spec, fn=fn)
        log.info("tool.registered", tool=spec.id, network=spec.network.value,
                 approval=spec.approval_required)

    def list(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    async def invoke(
        self, tool_id: str, args: dict[str, Any], *, allowed_tools: list[str] | None = None
    ) -> dict[str, Any]:
        if tool_id not in self._tools:
            raise KeyError(f"unknown tool: {tool_id}")
        if allowed_tools is not None and tool_id not in allowed_tools:
            raise PermissionError(f"tool '{tool_id}' not permitted for this agent")
        tool = self._tools[tool_id]
        if tool.spec.approval_required:
            raise PermissionError(f"tool '{tool_id}' requires human approval")
        if tool.spec.audit:
            log.info("tool.invoke", tool=tool_id, args_keys=sorted(args.keys()))
        result = await tool.fn(args)
        if tool.spec.audit:
            log.info("tool.result", tool=tool_id, ok=result.get("ok", True))
        return result


def build_default_registry() -> ToolRegistry:
    from provengo.tools.filesystem.fs_tools import register_fs_tools
    from provengo.tools.git.git_tools import register_git_tools

    reg = ToolRegistry()
    register_fs_tools(reg)
    register_git_tools(reg)
    return reg
