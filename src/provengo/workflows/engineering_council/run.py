"""engineering-council workflow runner (§15). Parallel local-model participants +
consolidation + human approval checkpoint, persisted via Postgres checkpointer."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from provengo.engine.orchestration.council import (
    build_engineering_council,
    council_result_json,
    default_participants,
)
from provengo.engine.state import DataSensitivity, ExecutionState, new_execution_state
from provengo.observability.logging import configure_logging, get_logger
from provengo.persistence.checkpoints import postgres_checkpointer
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.gateway import build_default_gateway
from provengo.settings import Settings, get_settings

log = get_logger("council.run")

DEMO_REQUIREMENT = (
    "Design a high-performance, event-driven transaction processing platform using Go, "
    "NATS JetStream and PostgreSQL with transactional consistency, idempotency, horizontal "
    "scalability, observability and predictable failure recovery."
)


async def run_council(
    settings: Settings, requirement: str, *, auto_approve: bool = True
) -> tuple[ExecutionState, dict[str, Any]]:
    gateway = build_default_gateway(settings)
    participants = default_participants(gateway, settings)
    graph = build_engineering_council(participants, gateway, settings)
    init = new_execution_state(
        "engineering-council", requirement, sensitivity=DataSensitivity.INTERNAL
    )
    config: dict[str, Any] = {"configurable": {"thread_id": init["execution_id"]}}
    from provengo.engine import cancellation
    cancellation.register(init["execution_id"])
    await exe_repo.record_start(settings.database_url, init)

    async with postgres_checkpointer(settings.database_url) as saver:
        # HITL: pause before human_approval; execution state is checkpointed to Postgres.
        app = graph.compile(checkpointer=saver, interrupt_before=["human_approval"])
        log.info("council.start", execution_id=init["execution_id"],
                 participants=[p.label for p in participants])
        await app.ainvoke(init, config=config)  # runs to the interrupt
        snapshot = await app.aget_state(config)
        log.info("council.interrupted", next=snapshot.next)

        if auto_approve:
            # Inject human decision and resume from the checkpoint (proves resumption).
            await app.aupdate_state(
                config, {"approvals": [{"kind": "council", "decision": "approved"}]}
            )
            final: ExecutionState = await app.ainvoke(None, config=config)
        else:
            final = snapshot.values  # paused, awaiting external approval

    final["execution_id"] = init["execution_id"]
    cancellation.clear(init["execution_id"])
    await exe_repo.record_finish(settings.database_url, final)

    # Persist participant + consolidation outputs as artifacts for the dashboard council view.
    from provengo.tools.artifacts import ArtifactStore
    store = ArtifactStore(settings.database_url)
    for r in final.get("agent_results", []):
        role = (r.structured or {}).get("role")
        if role == "participant":
            await store.put(init["execution_id"], f"participant:{r.structured['label']}",
                            f"{r.structured['label']}.md",
                            f"# {r.structured['label']} ({r.model_id})\n\n{r.output}")
        elif role == "consolidation":
            await store.put(init["execution_id"], "consolidation",
                            "consolidation.md", r.output)
    return final, council_result_json(final)


async def main() -> None:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    _, result = await run_council(s, DEMO_REQUIREMENT, auto_approve=True)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
