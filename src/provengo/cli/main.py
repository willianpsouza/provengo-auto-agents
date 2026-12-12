"""Platform CLI (§21 management via CLI)."""
from __future__ import annotations

import asyncio
import json

import typer

from provengo.engine.orchestration import load_registry
from provengo.observability.logging import configure_logging
from provengo.providers.gateway import build_default_gateway
from provengo.settings import get_settings

app = typer.Typer(help="ProvengoAutoAgents CLI", no_args_is_help=True)


@app.command()
def providers() -> None:
    """List providers and health."""
    s = get_settings()
    configure_logging(s.log_level, False)
    gw = build_default_gateway(s)
    health = asyncio.run(gw.health_all())
    for p in gw.list_providers():
        h = health[p.id]
        mark = "OK" if h.healthy else "DOWN"
        typer.echo(f"[{mark}] {p.id:10} kind={p.kind.value:5} billing={p.billing_mode.value:12} {h.detail}")


@app.command()
def agents() -> None:
    """List registered agents."""
    reg = load_registry(get_settings())
    for a in reg.list():
        state = "enabled" if a.enabled else "disabled"
        typer.echo(f"{a.id:14} v{a.version:8} [{state}] provider={a.model.provider} {a.name}")


@app.command()
def run(agent_id: str = "architect", requirement: str = "Describe a task REST API.") -> None:
    """Run a single agent against a requirement (real local inference)."""
    from provengo.engine.execution import run_single_agent

    s = get_settings()
    configure_logging(s.log_level, False)
    final = asyncio.run(run_single_agent(s, agent_id, requirement))
    typer.echo(json.dumps(
        {"execution_id": final.get("execution_id"), "status": final.get("status"),
         "results": [r.model_dump(mode="json") for r in final.get("agent_results", [])]},
        indent=2, default=str,
    ))


if __name__ == "__main__":
    app()
