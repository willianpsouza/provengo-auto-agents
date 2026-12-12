"""software-engineering-pipeline entrypoint (§30). Delegates to the full pipeline:
architect spec (local Llama) -> codex codegen -> go build -> go test -> bounded fix -> gate.
"""
from __future__ import annotations

import asyncio
import json

from provengo.observability.logging import configure_logging
from provengo.settings import get_settings
from provengo.workflows.software_engineering.pipeline import run_software_pipeline

REQUIREMENT = (
    "Design and implement a small REST API in Go (go-chi/chi router) for managing tasks, "
    "with CRUD endpoints, JSON responses and automated tests."
)


async def main() -> None:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    result = await run_software_pipeline(s, REQUIREMENT)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
