"""Strongly typed, versioned execution state (§17) + explicit reducers for LangGraph."""
from __future__ import annotations

import enum
import operator
from datetime import datetime, timezone
from typing import Annotated, Any
from uuid import uuid4

from pydantic import BaseModel, Field
from typing_extensions import TypedDict

STATE_VERSION = "1.0.0"


class ExecutionStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    RETRYING = "RETRYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class DataSensitivity(str, enum.Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class AgentResult(BaseModel):
    agent_id: str
    agent_version: str = "0.0.0"
    provider_id: str
    model_id: str
    output: str
    structured: dict[str, Any] | None = None
    latency_ms: float | None = None
    usage: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ArtifactRef(BaseModel):
    """Large artifacts live outside state; referenced by id/path/hash (§17)."""
    id: str
    path: str
    sha256: str
    kind: str


def _merge_results(a: list[AgentResult], b: list[AgentResult]) -> list[AgentResult]:
    return a + b


class ExecutionState(TypedDict, total=False):
    """LangGraph channel schema. Concurrent updates use explicit reducers."""
    state_version: str
    execution_id: str
    workflow_id: str
    workflow_version: str
    parent_execution_id: str | None
    status: str
    sensitivity: str
    requirement: str
    specification: dict[str, Any]
    # concurrent fan-in merges
    agent_results: Annotated[list[AgentResult], _merge_results]
    errors: Annotated[list[str], operator.add]
    artifacts: Annotated[list[ArtifactRef], operator.add]
    retries: dict[str, int]
    approvals: list[dict[str, Any]]
    iteration: int


def new_execution_state(
    workflow_id: str,
    requirement: str,
    *,
    workflow_version: str = "1.0.0",
    sensitivity: DataSensitivity = DataSensitivity.CONFIDENTIAL,
) -> ExecutionState:
    return ExecutionState(
        state_version=STATE_VERSION,
        execution_id=str(uuid4()),
        workflow_id=workflow_id,
        workflow_version=workflow_version,
        parent_execution_id=None,
        status=ExecutionStatus.PENDING.value,
        sensitivity=sensitivity.value,  # CONFIDENTIAL default → local-only (§26)
        requirement=requirement,
        specification={},
        agent_results=[],
        errors=[],
        artifacts=[],
        retries={},
        approvals=[],
        iteration=0,
    )
