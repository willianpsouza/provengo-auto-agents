"""Execution coordination: compile + run workflows with checkpointing (§13)."""
from __future__ import annotations

from typing import Any

from provengo.engine.orchestration import build_single_agent_workflow, load_registry
from provengo.engine.state import ExecutionState, new_execution_state
from provengo.observability.logging import get_logger
from provengo.persistence.checkpoints import postgres_checkpointer
from provengo.providers.gateway import build_default_gateway
from provengo.settings import Settings

log = get_logger("execution")


async def run_single_agent(
    settings: Settings,
    agent_id: str,
    requirement: str,
    *,
    workflow_id: str = "single-agent",
) -> ExecutionState:
    """Run one agent end-to-end with a persistent Postgres checkpoint."""
    gateway = build_default_gateway(settings)
    registry = load_registry(settings)
    agent = registry.get(agent_id)

    graph = build_single_agent_workflow(agent, gateway, settings)
    init = new_execution_state(workflow_id, requirement)
    config: dict[str, Any] = {"configurable": {"thread_id": init["execution_id"]}}

    async with postgres_checkpointer(settings.database_url) as saver:
        app = graph.compile(checkpointer=saver)
        log.info("execution.start", execution_id=init["execution_id"],
                 workflow_id=workflow_id, agent_id=agent_id)
        final: ExecutionState = await app.ainvoke(init, config=config)
        log.info("execution.complete", execution_id=init["execution_id"],
                 status=final.get("status"))
        return final
