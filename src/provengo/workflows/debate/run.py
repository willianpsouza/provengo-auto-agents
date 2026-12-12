"""debate workflow runner (§14). R-round adversarial debate across registered providers +
neutral local arbiter + human-approval checkpoint, persisted via the Postgres checkpointer."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from provengo.engine.orchestration.council import Participant, default_participants
from provengo.engine.orchestration.debate import (
    build_debate,
    debate_result_json,
)
from provengo.engine.state import DataSensitivity, ExecutionState, new_execution_state
from provengo.observability.logging import configure_logging, get_logger
from provengo.persistence.checkpoints import postgres_checkpointer
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.gateway import build_default_gateway
from provengo.settings import Settings, get_settings

log = get_logger("debate.run")

DEMO_REQUIREMENT = (
    "Should a new payment-reconciliation service store money amounts as integer minor units "
    "or as decimals, and how should it guarantee idempotent settlement under retries?"
)


async def run_debate(settings: Settings, requirement: str, *, rounds: int = 2,
                     auto_approve: bool = True,
                     participants: list[Participant] | None = None,
                     ) -> tuple[ExecutionState, dict[str, Any]]:
    gateway = build_default_gateway(settings)
    participants = participants or default_participants(gateway, settings)
    graph = build_debate(participants, gateway, settings, rounds=rounds)
    init = new_execution_state("debate", requirement, sensitivity=DataSensitivity.INTERNAL)
    config: dict[str, Any] = {"configurable": {"thread_id": init["execution_id"]}}
    from provengo.engine import cancellation
    cancellation.register(init["execution_id"])
    await exe_repo.record_start(settings.database_url, init)

    async with postgres_checkpointer(settings.database_url) as saver:
        app = graph.compile(checkpointer=saver, interrupt_before=["human_approval"])
        log.info("debate.start", execution_id=init["execution_id"], rounds=rounds,
                 participants=[p.label for p in participants])
        await app.ainvoke(init, config=config)
        snapshot = await app.aget_state(config)
        log.info("debate.interrupted", next=snapshot.next)
        if auto_approve:
            await app.aupdate_state(
                config, {"approvals": [{"kind": "debate", "decision": "approved"}]})
            final: ExecutionState = await app.ainvoke(None, config=config)
        else:
            final = snapshot.values

    final["execution_id"] = init["execution_id"]
    cancellation.clear(init["execution_id"])
    await exe_repo.record_finish(settings.database_url, final)

    from provengo.tools.artifacts import ArtifactStore
    store = ArtifactStore(settings.database_url)
    for r in final.get("agent_results", []):
        s = r.structured or {}
        if s.get("role") == "debate":
            await store.put(init["execution_id"], f"debate:{s['label']}:r{s['round']}",
                            f"{s['label']}_r{s['round']}.md",
                            f"# {s['label']} — round {s['round']} ({r.model_id})\n\n{r.output}")
        elif s.get("role") == "consolidation":
            await store.put(init["execution_id"], "consolidation", "consolidation.md", r.output)
    return final, debate_result_json(final)


async def main() -> None:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    _, result = await run_debate(s, DEMO_REQUIREMENT, rounds=2, auto_approve=True)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
