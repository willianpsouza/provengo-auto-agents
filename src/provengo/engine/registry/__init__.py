"""Configuration-driven agent registry (§11). Load agent.yaml + system.md; validate."""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class ModelConfig(BaseModel):
    provider: str = "llama"
    model: str | None = None
    temperature: float = 0.1


class ExecutionConfig(BaseModel):
    max_iterations: int = 10
    timeout_seconds: int = 300
    concurrency: int = 1


class WorkspaceConfig(BaseModel):
    isolation: str = "worktree"
    sandbox: bool = True


class ApprovalConfig(BaseModel):
    merge: str = "required"
    deployment: str = "required"


class DataPolicy(BaseModel):
    external_transmission: str = "denied"  # safe default (§26)


class AgentDefinition(BaseModel):
    id: str
    name: str
    version: str = "1.0.0"
    enabled: bool = True
    description: str = ""
    model: ModelConfig = Field(default_factory=ModelConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    tools: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)  # process skills composed into the prompt
    workspace: WorkspaceConfig = Field(default_factory=WorkspaceConfig)
    approval: ApprovalConfig = Field(default_factory=ApprovalConfig)
    data_policy: DataPolicy = Field(default_factory=DataPolicy)
    prompt: str = "system.md"
    system_prompt: str = ""  # resolved from prompt file


class AgentRegistry:
    def __init__(self, agents_dir: Path) -> None:
        self._dir = agents_dir
        self._agents: dict[str, AgentDefinition] = {}

    def load(self) -> None:
        self._agents.clear()
        for cfg in sorted(self._dir.glob("*/agent.yaml")):
            raw = yaml.safe_load(cfg.read_text()) or {}
            definition = AgentDefinition.model_validate(raw)  # validate before register
            prompt_path = cfg.parent / definition.prompt
            if prompt_path.exists():
                definition.system_prompt = prompt_path.read_text()
            self._agents[definition.id] = definition

    def get(self, agent_id: str) -> AgentDefinition:
        return self._agents[agent_id]

    def list(self) -> list[AgentDefinition]:
        return list(self._agents.values())

    def enabled(self) -> list[AgentDefinition]:
        return [a for a in self._agents.values() if a.enabled]
