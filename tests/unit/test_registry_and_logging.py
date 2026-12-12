from pathlib import Path

from provengo.engine.registry import AgentRegistry
from provengo.observability.logging import _redact


def test_registry_loads_architect():
    reg = AgentRegistry(Path("agents"))
    reg.load()
    architect = reg.get("architect")
    assert architect.name == "Software Architect"
    assert architect.data_policy.external_transmission == "denied"
    assert architect.system_prompt  # loaded from system.md


def test_log_redaction_hides_secrets():
    event = {"api_key": "sk-secret", "openai_api_key": "x", "msg": "hi"}
    out = _redact(None, "info", event)
    assert out["api_key"] == "***REDACTED***"
    assert out["openai_api_key"] == "***REDACTED***"
    assert out["msg"] == "hi"
