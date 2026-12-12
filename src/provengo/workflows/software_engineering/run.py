"""First demonstration workflow entrypoint (§30).

NOTE: the full pipeline (compile/test/review/correction) is Phase 4+. This slice runs
the architect to produce a real structured spec from the demo requirement via local
inference, and persists the execution. Extended per IMPLEMENTATION_STATUS.md.
"""
from __future__ import annotations

import asyncio
import json

from provengo.engine.execution import run_single_agent
from provengo.observability.logging import configure_logging
from provengo.settings import get_settings

REQUIREMENT = (
    "Design and implement a small REST API in Go (go-chi/chi router) for managing tasks, "
    "using PostgreSQL for persistence, Docker Compose, database migrations, OpenAPI "
    "documentation and automated tests."
)


async def main() -> None:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    final = await run_single_agent(
        s, "architect", REQUIREMENT, workflow_id="software-engineering-pipeline"
    )
    print(json.dumps(
        {"execution_id": final.get("execution_id"), "status": final.get("status"),
         "results": [r.model_dump(mode="json") for r in final.get("agent_results", [])]},
        indent=2, default=str,
    ))


if __name__ == "__main__":
    asyncio.run(main())
