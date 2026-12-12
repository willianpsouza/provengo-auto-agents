"""dynamic-decomposition workflow runner (§14). Supervisor plans subtasks at runtime, workers
execute them in parallel, an aggregator synthesizes one deliverable. Postgres-checkpointed."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from provengo.engine.orchestration.decomposition import (
    build_decomposition,
    decomposition_result_json,
)
from provengo.engine.state import DataSensitivity, ExecutionState, new_execution_state
from provengo.observability.logging import configure_logging, get_logger
from provengo.persistence.checkpoints import postgres_checkpointer
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.gateway import build_default_gateway
from provengo.settings import Settings, get_settings

log = get_logger("decompose.run")

DEMO_REQUIREMENT = (
    "Build a URL-shortener service: short-code generation, redirect, click analytics, an "
    "admin API, and rate limiting."
)


async def run_decomposition(settings: Settings, requirement: str,
                            ) -> tuple[ExecutionState, dict[str, Any]]:
    gateway = build_default_gateway(settings)
    graph = build_decomposition(gateway, settings)
    init = new_execution_state("decomposition", requirement,
                               sensitivity=DataSensitivity.INTERNAL)
    config: dict[str, Any] = {"configurable": {"thread_id": init["execution_id"]}}
    from provengo.engine import cancellation
    cancellation.register(init["execution_id"])
    await exe_repo.record_start(settings.database_url, init)

    async with postgres_checkpointer(settings.database_url) as saver:
        app = graph.compile(checkpointer=saver)
        log.info("decompose.start", execution_id=init["execution_id"])
        final: ExecutionState = await app.ainvoke(init, config=config)

    final["execution_id"] = init["execution_id"]
    cancellation.clear(init["execution_id"])
    await exe_repo.record_finish(settings.database_url, final)

    from provengo.tools.artifacts import ArtifactStore
    store = ArtifactStore(settings.database_url)
    for r in final.get("agent_results", []):
        s = r.structured or {}
        if s.get("role") == "subtask":
            await store.put(init["execution_id"], f"subtask:{s['id']}",
                            f"{s['id']}.md", f"# {s['title']} ({s['face']})\n\n{r.output}")
        elif s.get("role") == "aggregate":
            await store.put(init["execution_id"], "deliverable", "deliverable.md", r.output)
    return final, decomposition_result_json(final)


async def main() -> None:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    _, result = await run_decomposition(s, DEMO_REQUIREMENT)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
