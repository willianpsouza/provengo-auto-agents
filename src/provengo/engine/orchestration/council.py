"""Parallel council + consolidation + human-in-the-loop (§14, §15).

Independent participants analyze the SAME requirement in isolation (no cross-exposure,
to reduce premature convergence), then a consolidation node identifies agreements /
disagreements and drafts an ADR. Optional human approval checkpoint via interrupt.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph

from provengo.engine.cancellation import is_cancelled
from provengo.engine.state import AgentResult, ExecutionState, ExecutionStatus
from provengo.observability.logging import bind_execution, get_logger
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.base import AgentTaskRequest, ChatMessage, ChatRequest
from provengo.providers.gateway import ProviderGateway
from provengo.settings import Settings

log = get_logger("council")

PARTICIPANT_PROMPT = (
    "You are an independent principal engineer. Analyze the requirement and produce a "
    "concise architectural proposal: key components, main decisions, failure scenarios, "
    "and explicit assumptions. Do not fabricate. Be decisive."
)

CONSOLIDATION_PROMPT = (
    "You are a neutral technical arbiter. You are given independent proposals from "
    "several engineers for the SAME requirement. Produce a structured consolidation with "
    "these sections exactly:\n"
    "## Agreements\n## Disagreements\n## Verified Facts\n## Assumptions\n"
    "## Unresolved (needs human arbitration)\n## Recommended Decision (ADR draft)\n"
    "Attribute points to participants by label. Do not invent consensus."
)


@dataclass(frozen=True)
class Participant:
    """A council seat. provider_id must be registered; model selects the engine."""
    label: str
    provider_id: str
    model: str


def make_participant_node(p: Participant, gateway: ProviderGateway, settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value, "agent_results": []}
        bind_execution(execution_id=state.get("execution_id", ""),
                       workflow_id=state.get("workflow_id", ""),
                       agent_id=f"council:{p.label}", provider_id=p.provider_id)
        gateway.assert_external_allowed(p.provider_id)
        # ISOLATION: participant sees only the requirement, never peers' outputs (§15).
        start = time.perf_counter()
        log.info("council.participant.start", label=p.label,
                 provider=p.provider_id, model=p.model)
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    f"participant.start:{p.label}", provider_id=p.provider_id,
                                    status="RUNNING")

        if gateway.is_agent_runtime(p.provider_id):
            runtime = gateway.agent_provider(p.provider_id)
            prompt = f"{PARTICIPANT_PROMPT}\n\nRequirement:\n{state.get('requirement', '')}"
            ares = await runtime.run_task(AgentTaskRequest(
                prompt=prompt, model=p.model, timeout_seconds=600))
            text, model_id, latency, usage = (
                ares.text, ares.runtime, ares.latency_ms, ares.usage.model_dump())
        else:
            provider = gateway.model_provider(p.provider_id)
            resp = await provider.chat(ChatRequest(
                model=p.model or "",
                messages=[ChatMessage(role="system", content=PARTICIPANT_PROMPT),
                          ChatMessage(role="user", content=state.get("requirement", ""))],
                temperature=0.2, timeout_seconds=600))
            text, model_id, latency, usage = (
                resp.text, resp.model, resp.latency_ms, resp.usage.model_dump())

        _ms = (time.perf_counter() - start) * 1000
        log.info("council.participant.done", label=p.label, provider=p.provider_id,
                 latency_ms=round(_ms, 1))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    f"participant.done:{p.label}", provider_id=p.provider_id,
                                    model_id=model_id, duration_ms=_ms, status="COMPLETED")
        result = AgentResult(
            agent_id=f"council:{p.label}", provider_id=p.provider_id,
            model_id=model_id, output=text, latency_ms=latency, usage=usage,
            structured={"role": "participant", "label": p.label},
            created_at=datetime.now(UTC),
        )
        return {"agent_results": [result]}

    return node


def make_consolidation_node(gateway: ProviderGateway, settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value}
        bind_execution(execution_id=state.get("execution_id", ""),
                       agent_id="council:consolidator", provider_id="llama")
        participants = [r for r in state.get("agent_results", [])
                        if (r.structured or {}).get("role") == "participant"]
        bundle = "\n\n".join(
            f"### Participant {r.structured['label']} (model={r.model_id})\n{r.output}"
            for r in participants
        )
        provider = gateway.model_provider(gateway.default_local_provider_id())
        req = ChatRequest(
            model=settings.llama_default_model,
            messages=[ChatMessage(role="system", content=CONSOLIDATION_PROMPT),
                      ChatMessage(role="user",
                                  content=f"Requirement:\n{state.get('requirement','')}\n\n"
                                          f"Independent proposals:\n{bundle}")],
            temperature=0.1, timeout_seconds=600,
        )
        start = time.perf_counter()
        log.info("council.consolidate.start", participants=len(participants))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "consolidate.start", provider_id="llama", status="RUNNING")
        resp = await provider.chat(req)
        _ms = (time.perf_counter() - start) * 1000
        log.info("council.consolidate.done", latency_ms=round(_ms, 1))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "consolidate.done", provider_id="llama",
                                    duration_ms=_ms, status="AWAITING_APPROVAL")
        result = AgentResult(
            agent_id="council:consolidator", provider_id=resp.provider_id,
            model_id=resp.model, output=resp.text, latency_ms=resp.latency_ms,
            usage=resp.usage.model_dump(), structured={"role": "consolidation"},
            created_at=datetime.now(UTC),
        )
        return {"agent_results": [result],
                "status": ExecutionStatus.AWAITING_APPROVAL.value}

    return node


def make_human_approval_node() -> Any:
    """Checkpoint node. Graph is compiled with interrupt_before this node, so execution
    pauses here and resumes only after a human decision is injected (§13 HITL)."""
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value}
        decision = (state.get("approvals") or [{}])[-1].get("decision", "approved")
        status = (ExecutionStatus.COMPLETED.value if decision == "approved"
                  else ExecutionStatus.CANCELLED.value)
        log.info("council.approval.resolved", decision=decision, status=status)
        return {"status": status}

    return node


def build_engineering_council(
    participants: list[Participant], gateway: ProviderGateway, settings: Settings
) -> StateGraph:
    graph: StateGraph = StateGraph(ExecutionState)
    for p in participants:
        graph.add_node(f"participant_{p.label}", make_participant_node(p, gateway, settings))
        graph.add_edge(START, f"participant_{p.label}")          # fan-out (parallel)
        graph.add_edge(f"participant_{p.label}", "consolidate")  # fan-in
    graph.add_node("consolidate", make_consolidation_node(gateway, settings))
    graph.add_node("human_approval", make_human_approval_node())
    graph.add_edge("consolidate", "human_approval")
    graph.add_edge("human_approval", END)
    return graph


def default_participants(gateway: ProviderGateway, settings: Settings) -> list[Participant]:
    """Real multi-provider council: local Llama + any registered agent runtimes
    (codex, anthropic). Falls back to local-model diversity if no runtimes are up."""
    registered = {p.id for p in gateway.list_providers()}
    seats: list[Participant] = [
        Participant("llama", "llama", settings.llama_default_model),
    ]
    if "codex" in registered:
        seats.append(Participant("codex", "codex", None))
    if "anthropic" in registered:
        seats.append(Participant("anthropic", "anthropic", None))
    if len(seats) == 1:  # no external runtimes → local-model diversity
        seats += [Participant("gemma", "llama", "gemma4:latest"),
                  Participant("qwenvl", "llama", "qwen2.5vl:7b")]
    return seats


def council_result_json(final: ExecutionState) -> dict[str, Any]:
    out = {"execution_id": final.get("execution_id"), "status": final.get("status"),
           "participants": [], "consolidation": None}
    for r in final.get("agent_results", []):
        role = (r.structured or {}).get("role")
        if role == "participant":
            out["participants"].append(
                {"label": r.structured["label"], "model": r.model_id,
                 "latency_ms": r.latency_ms, "output": r.output})
        elif role == "consolidation":
            out["consolidation"] = {"model": r.model_id, "output": r.output}
    return json.loads(json.dumps(out, default=str))
