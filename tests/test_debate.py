"""Structural tests for the debate graph (no inference): nodes + round barriers wired."""
from __future__ import annotations

from provengo.engine.orchestration.council import Participant
from provengo.engine.orchestration.debate import build_debate, debate_result_json


class _DummyGateway:
    """build_debate only stores node closures; the gateway is used at run time, not build."""


def _parts():
    return [Participant("alpha", "llama", "m"), Participant("beta", "llama", "m")]


def test_build_debate_has_round_nodes_and_arbiter():
    graph = build_debate(_parts(), _DummyGateway(), settings=None, rounds=2)  # type: ignore[arg-type]
    nodes = set(graph.nodes)
    for nid in ("debate_alpha_r0", "debate_beta_r0", "debate_alpha_r1", "debate_beta_r1",
                "consolidate", "human_approval"):
        assert nid in nodes, nid


def test_build_debate_single_round_still_consolidates():
    graph = build_debate(_parts(), _DummyGateway(), settings=None, rounds=1)  # type: ignore[arg-type]
    nodes = set(graph.nodes)
    assert "debate_alpha_r0" in nodes and "debate_alpha_r1" not in nodes
    assert "consolidate" in nodes and "human_approval" in nodes


def test_debate_result_json_groups_by_round():
    from provengo.engine.state import AgentResult

    def mk(label, rnd, out):
        return AgentResult(agent_id=f"debate:{label}:r{rnd}", provider_id="llama",
                           model_id="m", output=out, latency_ms=1.0, usage={},
                           structured={"role": "debate", "label": label, "round": rnd})

    cons = AgentResult(agent_id="debate:arbiter", provider_id="llama", model_id="m",
                       output="ADR", latency_ms=1.0, usage={},
                       structured={"role": "consolidation"})
    state = {"execution_id": "x", "status": "COMPLETED",
             "agent_results": [mk("a", 0, "o"), mk("b", 0, "o"), mk("a", 1, "r"), cons]}
    out = debate_result_json(state)  # type: ignore[arg-type]
    assert [r["round"] for r in out["rounds"]] == [0, 1]
    assert out["rounds"][0]["turns"][0]["label"] == "a"
    assert out["consolidation"]["output"] == "ADR"
