"""LangGraph orchestration (§13). Agent nodes + Postgres checkpointing."""
from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph

from provengo.engine.cancellation import is_cancelled
from provengo.engine.registry import AgentDefinition, AgentRegistry
from provengo.engine.state import AgentResult, ExecutionState, ExecutionStatus
from provengo.observability import metrics
from provengo.observability.logging import bind_execution, get_logger
from provengo.observability.tracing import span
from provengo.providers.base import AgentTaskRequest, ChatMessage, ChatRequest
from provengo.providers.gateway import ProviderGateway
from provengo.settings import Settings

log = get_logger("orchestration")


def make_agent_node(
    agent: AgentDefinition, gateway: ProviderGateway, settings: Settings
) -> Any:
    """Build a LangGraph node that runs one specialized agent via its provider."""

    async def node(state: ExecutionState) -> dict[str, Any]:
        eid = state.get("execution_id", "")
        if is_cancelled(eid):  # cooperative cancellation: skip work, short-circuit
            log.info("agent.cancelled", execution_id=eid, agent_id=agent.id)
            return {"status": ExecutionStatus.CANCELLED.value, "agent_results": []}
        bind_execution(
            execution_id=eid,
            workflow_id=state.get("workflow_id", ""),
            agent_id=agent.id,
            provider_id=agent.model.provider,
        )
        gateway.assert_external_allowed(agent.model.provider)  # safety gate
        started = time.perf_counter()

        if gateway.is_agent_runtime(agent.model.provider):
            # Dispatch to a registered agent handler (codex/claude via host bridge, §10).
            runtime = gateway.agent_provider(agent.model.provider)
            prompt = f"{agent.system_prompt or agent.name}\n\n{state.get('requirement', '')}"
            log.info("agent.start", runtime=agent.model.provider)
            with span("agent.run", agent_id=agent.id, provider=agent.model.provider,
                      runtime=True):
                ares = await runtime.run_task(AgentTaskRequest(
                    prompt=prompt, model=agent.model.model,
                    timeout_seconds=float(agent.execution.timeout_seconds)))
            elapsed = time.perf_counter() - started
            log.info("agent.done", runtime=agent.model.provider,
                     latency_ms=round(elapsed * 1000, 1), status="COMPLETED")
            metrics.agent_duration.labels(agent.id, agent.model.provider).observe(elapsed)
            metrics.provider_latency.labels(agent.model.provider).observe(elapsed)
            metrics.provider_requests.labels(agent.model.provider, "ok").inc()
            if ares.usage.total_tokens:
                metrics.tokens_total.labels(agent.model.provider, "total").inc(
                    ares.usage.total_tokens)
            result = AgentResult(
                agent_id=agent.id, agent_version=agent.version,
                provider_id=ares.provider_id, model_id=ares.runtime,
                output=ares.text, latency_ms=ares.latency_ms,
                usage=ares.usage.model_dump(),
                structured={"session_id": ares.session_id},
                created_at=datetime.now(UTC))
            return {"agent_results": [result], "status": ExecutionStatus.COMPLETED.value}

        model_id = agent.model.model or settings.llama_default_model
        provider = gateway.model_provider(agent.model.provider)
        req = ChatRequest(
            model=model_id,
            messages=[
                ChatMessage(role="system", content=agent.system_prompt or agent.name),
                ChatMessage(role="user", content=state.get("requirement", "")),
            ],
            temperature=agent.model.temperature,
            timeout_seconds=float(agent.execution.timeout_seconds),
        )
        log.info("agent.start", model=model_id)
        with span("agent.run", agent_id=agent.id, provider=agent.model.provider, model=model_id):
            resp = await provider.chat(req)
        elapsed = time.perf_counter() - started
        log.info("agent.done", model=model_id,
                 latency_ms=round(elapsed * 1000, 1), status="COMPLETED")
        metrics.agent_duration.labels(agent.id, agent.model.provider).observe(elapsed)
        metrics.provider_latency.labels(agent.model.provider).observe(elapsed)
        metrics.provider_requests.labels(agent.model.provider, "ok").inc()
        if resp.usage.total_tokens:
            metrics.tokens_total.labels(agent.model.provider, "total").inc(
                resp.usage.total_tokens)
        result = AgentResult(
            agent_id=agent.id,
            agent_version=agent.version,
            provider_id=resp.provider_id,
            model_id=resp.model,
            output=resp.text,
            latency_ms=resp.latency_ms,
            usage=resp.usage.model_dump(),
            created_at=datetime.now(UTC),
        )
        return {"agent_results": [result], "status": ExecutionStatus.COMPLETED.value}

    return node


def build_single_agent_workflow(
    agent: AgentDefinition, gateway: ProviderGateway, settings: Settings
) -> StateGraph:
    """SINGLE AGENT strategy (§14): one specialized agent executes a task."""
    graph: StateGraph = StateGraph(ExecutionState)
    graph.add_node(agent.id, make_agent_node(agent, gateway, settings))
    graph.add_edge(START, agent.id)
    graph.add_edge(agent.id, END)
    return graph


def build_sequential_pipeline(
    agents: list[AgentDefinition], gateway: ProviderGateway, settings: Settings
) -> StateGraph:
    """SEQUENTIAL PIPELINE strategy (§14): agents run in order."""
    graph: StateGraph = StateGraph(ExecutionState)
    prev = START
    for agent in agents:
        graph.add_node(agent.id, make_agent_node(agent, gateway, settings))
        graph.add_edge(prev, agent.id)
        prev = agent.id
    graph.add_edge(prev, END)
    return graph


def load_registry(settings: Settings, agents_dir: str = "agents",
                  skills_dir: str = "skills") -> AgentRegistry:
    from pathlib import Path

    from provengo.engine.skills import compose_system_prompt, load_skills

    reg = AgentRegistry(Path(agents_dir))
    reg.load()
    # Compose each agent's declared process skills into its prompt (config, no engine change).
    try:
        skills = load_skills(skills_dir)
    except OSError:
        return reg
    for agent in reg.list():
        if agent.skills:
            agent.system_prompt = compose_system_prompt(
                agent.system_prompt or agent.name, agent.skills, skills)
    return reg
