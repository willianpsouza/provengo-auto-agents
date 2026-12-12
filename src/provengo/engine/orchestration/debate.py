"""Multi-agent DEBATE strategy (§14).

Unlike the council (independent, isolated proposals), debate is adversarial and iterative:
round 0 each participant answers alone; in every later round each participant sees its peers'
previous-round answers and must defend, concede, or refine. A neutral local arbiter then
consolidates the final round, with the same human-approval checkpoint as the council.

Rounds run as barriers: a round-r node has an incoming edge from every round-(r-1) node, so it
starts only once the whole previous round is in the transcript.
"""
from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph

from provengo.engine.cancellation import is_cancelled
from provengo.engine.orchestration.council import (
    CONSOLIDATION_PROMPT,
    Participant,
    make_human_approval_node,
)
from provengo.engine.state import AgentResult, ExecutionState, ExecutionStatus
from provengo.observability.logging import bind_execution, get_logger
from provengo.persistence.repositories import executions as exe_repo
from provengo.providers.base import AgentTaskRequest, ChatMessage, ChatRequest
from provengo.providers.gateway import ProviderGateway
from provengo.settings import Settings

log = get_logger("debate")

OPENING_PROMPT = (
    "You are a principal engineer in a structured debate. State your position on the "
    "requirement: key decisions, trade-offs, failure scenarios, explicit assumptions. Be "
    "decisive and concise. Do not fabricate."
)

REBUTTAL_PROMPT = (
    "You are a principal engineer in round {round} of a structured debate on the SAME "
    "requirement. Below are your peers' positions from the previous round. Critique them "
    "specifically, defend or revise your own position, and concede any point that is clearly "
    "stronger. Do not merely repeat yourself; move the debate forward. Be concise."
)


def _peer_transcript(state: ExecutionState, prev_round: int, exclude_label: str) -> str:
    peers = [r for r in state.get("agent_results", [])
             if (r.structured or {}).get("role") == "debate"
             and (r.structured or {}).get("round") == prev_round
             and (r.structured or {}).get("label") != exclude_label]
    return "\n\n".join(
        f"### {r.structured['label']} (model={r.model_id})\n{r.output}" for r in peers)


def make_debate_node(p: Participant, round_idx: int,
                     gateway: ProviderGateway, settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value, "agent_results": []}
        bind_execution(execution_id=state.get("execution_id", ""),
                       workflow_id=state.get("workflow_id", ""),
                       agent_id=f"debate:{p.label}:r{round_idx}", provider_id=p.provider_id)
        gateway.assert_external_allowed(p.provider_id)
        requirement = state.get("requirement", "")
        if round_idx == 0:
            system = OPENING_PROMPT
            user = f"Requirement:\n{requirement}"
        else:
            system = REBUTTAL_PROMPT.format(round=round_idx)
            transcript = _peer_transcript(state, round_idx - 1, p.label)
            user = (f"Requirement:\n{requirement}\n\n"
                    f"Peers' previous-round positions:\n{transcript}")

        start = time.perf_counter()
        log.info("debate.turn.start", label=p.label, round=round_idx, provider=p.provider_id)
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    f"debate.start:{p.label}:r{round_idx}",
                                    provider_id=p.provider_id, status="RUNNING")

        if gateway.is_agent_runtime(p.provider_id):
            runtime = gateway.agent_provider(p.provider_id)
            ares = await runtime.run_task(AgentTaskRequest(
                prompt=f"{system}\n\n{user}", model=p.model, timeout_seconds=600))
            text, model_id, latency, usage = (
                ares.text, ares.runtime, ares.latency_ms, ares.usage.model_dump())
        else:
            provider = gateway.model_provider(p.provider_id)
            resp = await provider.chat(ChatRequest(
                model=p.model or "",
                messages=[ChatMessage(role="system", content=system),
                          ChatMessage(role="user", content=user)],
                temperature=0.3, timeout_seconds=600))
            text, model_id, latency, usage = (
                resp.text, resp.model, resp.latency_ms, resp.usage.model_dump())

        _ms = (time.perf_counter() - start) * 1000
        log.info("debate.turn.done", label=p.label, round=round_idx, latency_ms=round(_ms, 1))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    f"debate.done:{p.label}:r{round_idx}",
                                    provider_id=p.provider_id, model_id=model_id,
                                    duration_ms=_ms, status="COMPLETED")
        result = AgentResult(
            agent_id=f"debate:{p.label}:r{round_idx}", provider_id=p.provider_id,
            model_id=model_id, output=text, latency_ms=latency, usage=usage,
            structured={"role": "debate", "label": p.label, "round": round_idx},
            created_at=datetime.now(UTC))
        return {"agent_results": [result]}

    return node


def make_debate_consolidation(final_round: int, gateway: ProviderGateway,
                              settings: Settings) -> Any:
    async def node(state: ExecutionState) -> dict[str, Any]:
        if is_cancelled(state.get("execution_id", "")):
            return {"status": ExecutionStatus.CANCELLED.value}
        bind_execution(execution_id=state.get("execution_id", ""),
                       agent_id="debate:arbiter", provider_id="llama")
        final = [r for r in state.get("agent_results", [])
                 if (r.structured or {}).get("role") == "debate"
                 and (r.structured or {}).get("round") == final_round]
        bundle = "\n\n".join(
            f"### {r.structured['label']} (model={r.model_id})\n{r.output}" for r in final)
        provider = gateway.model_provider(gateway.default_local_provider_id())
        start = time.perf_counter()
        log.info("debate.consolidate.start", positions=len(final))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "debate.consolidate.start", provider_id="llama",
                                    status="RUNNING")
        resp = await provider.chat(ChatRequest(
            model=settings.llama_default_model,
            messages=[ChatMessage(role="system", content=CONSOLIDATION_PROMPT),
                      ChatMessage(role="user",
                                  content=f"Requirement:\n{state.get('requirement','')}\n\n"
                                          f"Final-round positions:\n{bundle}")],
            temperature=0.1, timeout_seconds=600))
        _ms = (time.perf_counter() - start) * 1000
        log.info("debate.consolidate.done", latency_ms=round(_ms, 1))
        await exe_repo.record_event(settings.database_url, state.get("execution_id", ""),
                                    "debate.consolidate.done", provider_id="llama",
                                    duration_ms=_ms, status="AWAITING_APPROVAL")
        result = AgentResult(
            agent_id="debate:arbiter", provider_id=resp.provider_id, model_id=resp.model,
            output=resp.text, latency_ms=resp.latency_ms, usage=resp.usage.model_dump(),
            structured={"role": "consolidation"}, created_at=datetime.now(UTC))
        return {"agent_results": [result],
                "status": ExecutionStatus.AWAITING_APPROVAL.value}

    return node


def build_debate(participants: list[Participant], gateway: ProviderGateway,
                 settings: Settings, rounds: int = 2) -> StateGraph:
    """Build an R-round debate graph: fan-out per round, barrier between rounds, then arbiter."""
    rounds = max(1, rounds)
    graph: StateGraph = StateGraph(ExecutionState)
    layers: list[list[str]] = []
    for r in range(rounds):
        ids = []
        for p in participants:
            nid = f"debate_{p.label}_r{r}"
            graph.add_node(nid, make_debate_node(p, r, gateway, settings))
            ids.append(nid)
        layers.append(ids)

    for nid in layers[0]:
        graph.add_edge(START, nid)                      # round 0 fan-out
    for r in range(1, rounds):
        for src in layers[r - 1]:
            for dst in layers[r]:
                graph.add_edge(src, dst)                # barrier: round r waits on round r-1

    graph.add_node("consolidate", make_debate_consolidation(rounds - 1, gateway, settings))
    for nid in layers[-1]:
        graph.add_edge(nid, "consolidate")              # final-round fan-in
    graph.add_node("human_approval", make_human_approval_node())
    graph.add_edge("consolidate", "human_approval")
    graph.add_edge("human_approval", END)
    return graph


def debate_result_json(final: ExecutionState) -> dict[str, Any]:
    out: dict[str, Any] = {"execution_id": final.get("execution_id"),
                           "status": final.get("status"), "rounds": [], "consolidation": None}
    by_round: dict[int, list[dict[str, Any]]] = {}
    for r in final.get("agent_results", []):
        s = r.structured or {}
        if s.get("role") == "debate":
            by_round.setdefault(s.get("round", 0), []).append(
                {"label": s.get("label"), "model": r.model_id,
                 "latency_ms": r.latency_ms, "output": r.output})
        elif s.get("role") == "consolidation":
            out["consolidation"] = {"model": r.model_id, "output": r.output}
    out["rounds"] = [{"round": k, "turns": by_round[k]} for k in sorted(by_round)]
    return json.loads(json.dumps(out, default=str))
