from provengo.engine.state import (
    DataSensitivity,
    ExecutionStatus,
    new_execution_state,
)


def test_new_execution_state_defaults_confidential():
    st = new_execution_state("wf-1", "build X")
    assert st["status"] == ExecutionStatus.PENDING.value
    # Safe default: CONFIDENTIAL => local-only (§26)
    assert st["sensitivity"] == DataSensitivity.CONFIDENTIAL.value
    assert st["requirement"] == "build X"
    assert st["agent_results"] == []
    assert st["execution_id"]


def test_execution_ids_unique():
    a = new_execution_state("wf", "r")
    b = new_execution_state("wf", "r")
    assert a["execution_id"] != b["execution_id"]
