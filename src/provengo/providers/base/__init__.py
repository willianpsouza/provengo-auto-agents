"""Provider abstraction (§7, §9). Model providers vs agent providers, capability contracts.

Adding a provider must not require changing the core engine.
"""
from __future__ import annotations

import abc
import enum
from collections.abc import AsyncIterator

from pydantic import BaseModel, Field


class BillingMode(str, enum.Enum):
    LOCAL = "local"                        # local inference, free
    SUBSCRIPTION = "subscription"          # subscription-backed official runtime
    API_BILLED = "api_billed"              # paid API (gated)
    HUMAN_OPERATED = "human_operated"      # human runs it
    UNSUPPORTED = "unsupported"            # declared, not usable


class ProviderKind(str, enum.Enum):
    MODEL = "model"      # direct inference
    AGENT = "agent"      # autonomous agent runtime (CLI/SDK)


class Capabilities(BaseModel):
    """Normalized capability flags (§9). Never assume local == external."""
    streaming: bool = False
    tool_calling: bool = False
    json_schema: bool = False
    structured_output: bool = False
    long_context: bool = False
    parallel_inference: bool = False
    session_persistence: bool = False
    max_context_tokens: int | None = None
    max_output_tokens: int | None = None


class HealthStatus(BaseModel):
    healthy: bool
    detail: str = ""
    latency_ms: float | None = None


class ModelInfo(BaseModel):
    id: str
    context_tokens: int | None = None
    capabilities: Capabilities = Field(default_factory=Capabilities)


class ChatMessage(BaseModel):
    role: str  # system | user | assistant
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    temperature: float = 0.1
    max_output_tokens: int | None = None
    timeout_seconds: float = 120.0
    json_schema: dict | None = None


class ChatUsage(BaseModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class ChatResponse(BaseModel):
    text: str
    model: str
    provider_id: str
    usage: ChatUsage = Field(default_factory=ChatUsage)
    latency_ms: float | None = None


class BaseProvider(abc.ABC):
    """Common contract for all providers."""

    id: str
    kind: ProviderKind
    billing_mode: BillingMode

    @abc.abstractmethod
    async def health(self) -> HealthStatus: ...

    @abc.abstractmethod
    async def list_models(self) -> list[ModelInfo]: ...


class ModelProvider(BaseProvider):
    """Direct inference provider (§7 model providers)."""

    kind = ProviderKind.MODEL

    @abc.abstractmethod
    async def chat(self, request: ChatRequest) -> ChatResponse: ...

    @abc.abstractmethod
    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        """Yield text chunks. Implementations must be async generators."""
        raise NotImplementedError
        yield ""  # pragma: no cover


class AgentTaskRequest(BaseModel):
    prompt: str
    model: str | None = None
    timeout_seconds: float = 300.0
    session_id: str | None = None  # for resumption (§10)
    workspace: str | None = None   # run in this workspace (relative to bridge root)
    write: bool = False            # allow the agent to create/edit files there


class AgentTaskResult(BaseModel):
    text: str
    provider_id: str
    runtime: str
    session_id: str | None = None
    usage: ChatUsage = Field(default_factory=ChatUsage)
    latency_ms: float | None = None
    exit_code: int = 0


class AgentProvider(BaseProvider):
    """Autonomous agent runtime provider (§10). E.g. codex CLI, claude CLI.

    Runs through an officially supported, subscription-backed CLI. Credentials stay
    on the host (never in the container, never exposed to an agent, §8). Execution is
    mediated by the host agent-bridge; the container never shells the CLI directly.
    """

    kind = ProviderKind.AGENT

    @abc.abstractmethod
    async def run_task(self, request: AgentTaskRequest) -> AgentTaskResult: ...

    async def list_models(self) -> list[ModelInfo]:  # agent runtimes: runtime-defined
        return []
