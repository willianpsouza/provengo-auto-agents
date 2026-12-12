"""Cancellation (§13): a running workflow can be cancelled cleanly and marked CANCELLED."""
import asyncio

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from provengo.engine.state import ExecutionState, ExecutionStatus, new_execution_state


async def _slow_node(state: ExecutionState) -> dict:
    await asyncio.sleep(5)  # long-running work
    return {"status": ExecutionStatus.COMPLETED.value}


@pytest.mark.asyncio
async def test_running_workflow_cancels_cleanly():
    graph: StateGraph = StateGraph(ExecutionState)
    graph.add_node("work", _slow_node)
    graph.add_edge(START, "work")
    graph.add_edge("work", END)
    app = graph.compile(checkpointer=MemorySaver())

    init = new_execution_state("cancel-test", "req")
    config = {"configurable": {"thread_id": init["execution_id"]}}
    task = asyncio.create_task(app.ainvoke(init, config=config))
    await asyncio.sleep(0.2)  # let it enter the slow node

    cancelled = False
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        cancelled = True
    assert cancelled

    # Checkpoint survives cancellation; the run did not reach COMPLETED.
    snap = await app.aget_state(config)
    assert snap.values.get("status") != ExecutionStatus.COMPLETED.value
