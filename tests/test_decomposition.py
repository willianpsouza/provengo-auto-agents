"""Structural + parsing tests for dynamic decomposition (no inference)."""
from __future__ import annotations

from provengo.engine.orchestration.decomposition import (
    MAX_SUBTASKS,
    _parse_subtasks,
    build_decomposition,
    decomposition_result_json,
)


class _DummyGateway:
    pass


def test_build_decomposition_graph_nodes():
    graph = build_decomposition(_DummyGateway(), settings=None)  # type: ignore[arg-type]
    nodes = set(graph.nodes)
    assert {"plan", "work", "aggregate"} <= nodes


def test_parse_subtasks_extracts_and_caps():
    text = ('prose before {"subtasks": [' +
            ",".join(f'{{"id":"T{i}","title":"t{i}","face":"backend","detail":"d"}}'
                     for i in range(10)) + "]} trailing")
    subs = _parse_subtasks(text)
    assert len(subs) == MAX_SUBTASKS
    assert subs[0]["id"] == "T0" and subs[0]["face"] == "BACKEND"


def test_parse_subtasks_bad_json_returns_empty():
    assert _parse_subtasks("no json here") == []


def test_result_json_shapes_plan_subtasks_deliverable():
    from provengo.engine.state import AgentResult

    plan = AgentResult(agent_id="decompose:planner", provider_id="llama", model_id="m",
                       output="{}", latency_ms=1.0, usage={},
                       structured={"role": "plan", "subtasks": [{"id": "T1"}]})
    sub = AgentResult(agent_id="decompose:T1", provider_id="llama", model_id="m",
                      output="did T1", latency_ms=1.0, usage={},
                      structured={"role": "subtask", "id": "T1", "title": "t", "face": "BACKEND"})
    agg = AgentResult(agent_id="decompose:aggregator", provider_id="llama", model_id="m",
                      output="final", latency_ms=1.0, usage={},
                      structured={"role": "aggregate"})
    out = decomposition_result_json(
        {"execution_id": "x", "status": "COMPLETED",
         "agent_results": [plan, sub, agg]})  # type: ignore[arg-type]
    assert out["plan"] == [{"id": "T1"}]
    assert out["subtasks"][0]["output"] == "did T1"
    assert out["deliverable"]["output"] == "final"
