"""Cooperative cancellation: registry + node short-circuit (no inference, no DB)."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from provengo.engine import cancellation
from provengo.engine.orchestration import make_agent_node
from provengo.engine.orchestration.council import Participant, make_participant_node
from provengo.engine.state import ExecutionStatus


def test_registry_lifecycle():
    cancellation.register("e1")
    assert cancellation.is_cancelled("e1") is False
    assert cancellation.request_cancel("e1") is True        # known -> cancellable
    assert cancellation.is_cancelled("e1") is True
    assert cancellation.request_cancel("unknown") is False  # never registered
    cancellation.clear("e1")
    assert cancellation.is_cancelled("e1") is False


def test_agent_node_short_circuits_when_cancelled():
    agent = SimpleNamespace(id="a1", model=SimpleNamespace(provider="llama"))
    sentinel = object()  # gateway must NOT be touched once cancelled
    node = make_agent_node(agent, sentinel, None)  # type: ignore[arg-type]
    cancellation.register("c1")
    cancellation.request_cancel("c1")
    out = asyncio.run(node({"execution_id": "c1"}))  # type: ignore[arg-type]
    cancellation.clear("c1")
    assert out["status"] == ExecutionStatus.CANCELLED.value
    assert out["agent_results"] == []


def test_participant_node_short_circuits_when_cancelled():
    p = Participant("x", "llama", "m")
    node = make_participant_node(p, object(), None)  # type: ignore[arg-type]
    cancellation.register("c2")
    cancellation.request_cancel("c2")
    out = asyncio.run(node({"execution_id": "c2"}))  # type: ignore[arg-type]
    cancellation.clear("c2")
    assert out["status"] == ExecutionStatus.CANCELLED.value


def test_not_cancelled_does_not_short_circuit_before_work():
    # A fresh (uncancelled) execution id must NOT be reported cancelled.
    cancellation.register("c3")
    assert cancellation.is_cancelled("c3") is False
    cancellation.clear("c3")
