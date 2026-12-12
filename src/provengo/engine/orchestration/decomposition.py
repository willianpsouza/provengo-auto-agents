"""DYNAMIC DECOMPOSITION strategy (§14).

A supervisor plans at runtime: it breaks the requirement into independent subtasks, workers
execute them concurrently, and an aggregator synthesizes one deliverable. The plan is not a
fixed graph — the number and shape of subtasks come from the planner, so the graph stays
plan -> work -> aggregate while the fan-out happens dynamically inside the work node.
"""
from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph

from provengo.engine.cancellation import is_cancelled
from provengo.engine.state import AgentResult, ExecutionState, ExecutionStatus
from provengo.observability.logging import bind_execution, get_logger
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.base import ChatMessage, ChatRequest
from provengo.providers.gateway import ProviderGateway
from provengo.settings import Settings

log = get_logger("decompose")

MAX_SUBTASKS = 6

PLANNER_PROMPT = (
    "You are a supervisor engineer. Decompose the requirement into 3 to 6 INDEPENDENT, "
    "concretely-scoped subtasks that can be worked in parallel. Return ONLY a JSON object, no "
    "prose: {\"subtasks\": [{\"id\": \"T1\", \"title\": \"...\", \"face\": "
    "\"BACKEND|TESTS|ARCHITECTURE|OPERATION|DELIVERY|GOVERNANCE|FRONTEND\", \"detail\": "
    "\"one sentence of scope\"}]}. Do not invent work beyond the requirement."
)

WORKER_PROMPT = (
    "You own one subtask of a larger requirement. Produce a concrete, actionable result for "
    "YOUR subtask only — decisions, interfaces, or steps. Be specific and concise. Do not "
    "redo the whole project."
)

AGGREGATOR_PROMPT = (
    "You are the integrating engineer. You are given the original requirement and the results "
    "of independently-executed subtasks. Synthesize them into ONE coherent deliverable: the "
    "combined plan, how the parts fit, and any gaps or conflicts between subtask results. Do "
    "not fabricate agreement."
)


def _parse_subtasks(text: str) -> list[dict[str, Any]]:
    try:
        obj = json.loads(text[text.index("{"):text.rindex("}") + 1])
        subs = obj.get("subtasks", [])
    except (ValueError, json.JSONDecodeError):
        return []
    out = []
    for i, s in enumerate(subs[:MAX_SUBTASKS], 1):
        if not isinstance(s, dict):
            continue
        out.append({"id": s.get("id") or f"T{i}", "title": str(s.get("title", f"subtask {i}")),
                    "face": str(s.get("face", "BACKEND")).upper(),
                    "detail": str(s.get("detail", ""))})
    return out


def make_planner_node(gateway: ProviderGateway, settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value, "agent_results": []}
        bind_execution(execution_id=state.get("execution_id", ""),
                       agent_id="decompose:planner", provider_id="llama")
        provider = gateway.model_provider(gateway.default_local_provider_id())
        start = time.perf_counter()
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "decompose.plan.start", provider_id="llama", status="RUNNING")
        resp = await provider.chat(ChatRequest(
            model=settings.llama_default_model,
            messages=[ChatMessage(role="system", content=PLANNER_PROMPT),
                      ChatMessage(role="user",
                                  content=f"Requirement:\n{state.get('requirement','')}")],
            temperature=0.2, timeout_seconds=600))
        subtasks = _parse_subtasks(resp.text)
        _ms = (time.perf_counter() - start) * 1000
        log.info("decompose.plan.done", subtasks=len(subtasks), latency_ms=round(_ms, 1))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "decompose.plan.done", provider_id="llama",
                                    duration_ms=_ms, status="RUNNING")
        plan = AgentResult(
            agent_id="decompose:planner", provider_id=resp.provider_id, model_id=resp.model,
            output=resp.text, latency_ms=resp.latency_ms, usage=resp.usage.model_dump(),
            structured={"role": "plan", "subtasks": subtasks},
            created_at=datetime.now(UTC))
        return {"agent_results": [plan]}

    return node


def make_worker_node(gateway: ProviderGateway, settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value, "agent_results": []}
        bind_execution(execution_id=state.get("execution_id", ""),
                       agent_id="decompose:workers", provider_id="llama")
        plan = next((r for r in state.get("agent_results", [])
                     if (r.structured or {}).get("role") == "plan"), None)
        subtasks = (plan.structured.get("subtasks") if plan else []) or []
        provider = gateway.model_provider(gateway.default_local_provider_id())
        requirement = state.get("requirement", "")

        async def work(sub: dict[str, Any]) -> AgentResult:
            start = time.perf_counter()
            await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                        f"decompose.work.start:{sub['id']}", provider_id="llama",
                                        status="RUNNING")
            resp = await provider.chat(ChatRequest(
                model=settings.llama_default_model,
                messages=[ChatMessage(role="system", content=WORKER_PROMPT),
                          ChatMessage(role="user",
                                      content=f"Requirement:\n{requirement}\n\n"
                                              f"Your subtask [{sub['id']}] {sub['title']} "
                                              f"(face {sub['face']}): {sub['detail']}")],
                temperature=0.3, timeout_seconds=600))
            _ms = (time.perf_counter() - start) * 1000
            await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                        f"decompose.work.done:{sub['id']}", provider_id="llama",
                                        duration_ms=_ms, status="COMPLETED")
            return AgentResult(
                agent_id=f"decompose:{sub['id']}", provider_id=resp.provider_id,
                model_id=resp.model, output=resp.text, latency_ms=resp.latency_ms,
                usage=resp.usage.model_dump(),
                structured={"role": "subtask", "id": sub["id"], "title": sub["title"],
                            "face": sub["face"]},
                created_at=datetime.now(UTC))

        log.info("decompose.work.start", workers=len(subtasks))
        if not subtasks:
            return {"agent_results": []}
        results = await asyncio.gather(*(work(s) for s in subtasks))  # dynamic parallel fan-out
        log.info("decompose.work.done", workers=len(results))
        return {"agent_results": list(results)}

    return node


def make_aggregator_node(gateway: ProviderGateway, settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value}
        bind_execution(execution_id=state.get("execution_id", ""),
                       agent_id="decompose:aggregator", provider_id="llama")
        subs = [r for r in state.get("agent_results", [])
                if (r.structured or {}).get("role") == "subtask"]
        bundle = "\n\n".join(
            f"### [{r.structured['id']}] {r.structured['title']} ({r.structured['face']})\n"
            f"{r.output}" for r in subs)
        provider = gateway.model_provider(gateway.default_local_provider_id())
        start = time.perf_counter()
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "decompose.aggregate.start", provider_id="llama",
                                    status="RUNNING")
        resp = await provider.chat(ChatRequest(
            model=settings.llama_default_model,
            messages=[ChatMessage(role="system", content=AGGREGATOR_PROMPT),
                      ChatMessage(role="user",
                                  content=f"Requirement:\n{state.get('requirement','')}\n\n"
                                          f"Subtask results:\n{bundle}")],
            temperature=0.1, timeout_seconds=600))
        _ms = (time.perf_counter() - start) * 1000
        log.info("decompose.aggregate.done", subtasks=len(subs), latency_ms=round(_ms, 1))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "decompose.aggregate.done", provider_id="llama",
                                    duration_ms=_ms, status="COMPLETED")
        result = AgentResult(
            agent_id="decompose:aggregator", provider_id=resp.provider_id, model_id=resp.model,
            output=resp.text, latency_ms=resp.latency_ms, usage=resp.usage.model_dump(),
            structured={"role": "aggregate"}, created_at=datetime.now(UTC))
        return {"agent_results": [result], "status": ExecutionStatus.COMPLETED.value}

    return node


def build_decomposition(gateway: ProviderGateway, settings: Settings) -> StateGraph:
    graph: StateGraph = StateGraph(ExecutionState)
    graph.add_node("plan", make_planner_node(gateway, settings))
    graph.add_node("work", make_worker_node(gateway, settings))
    graph.add_node("aggregate", make_aggregator_node(gateway, settings))
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "work")
    graph.add_edge("work", "aggregate")
    graph.add_edge("aggregate", END)
    return graph


def decomposition_result_json(final: ExecutionState) -> dict[str, Any]:
    out: dict[str, Any] = {"execution_id": final.get("execution_id"),
                           "status": final.get("status"), "plan": [], "subtasks": [],
                           "deliverable": None}
    for r in final.get("agent_results", []):
        s = r.structured or {}
        if s.get("role") == "plan":
            out["plan"] = s.get("subtasks", [])
        elif s.get("role") == "subtask":
            out["subtasks"].append({"id": s.get("id"), "title": s.get("title"),
                                    "face": s.get("face"), "model": r.model_id,
                                    "latency_ms": r.latency_ms, "output": r.output})
        elif s.get("role") == "aggregate":
            out["deliverable"] = {"model": r.model_id, "output": r.output}
    return json.loads(json.dumps(out, default=str))
