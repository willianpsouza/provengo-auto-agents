from provengo.providers.base import AgentProvider, BillingMode, ProviderKind
from provengo.providers.agent_runtime import build_claude_provider, build_codex_provider
from provengo.providers.gateway import build_default_gateway
from provengo.settings import Settings


def test_agent_runtime_providers_are_subscription_agents():
    codex = build_codex_provider("http://bridge:8765", "tok")
    claude = build_claude_provider("http://bridge:8765", "tok")
    for p in (codex, claude):
        assert isinstance(p, AgentProvider)
        assert p.kind == ProviderKind.AGENT
        assert p.billing_mode == BillingMode.SUBSCRIPTION


def test_gateway_registers_agents_only_with_token():
    # No token → only local llama registered (no silent agent wiring).
    gw_none = build_default_gateway(Settings(AGENT_BRIDGE_TOKEN=""))
    ids_none = {p.id for p in gw_none.list_providers()}
    assert "codex" not in ids_none and "anthropic" not in ids_none

    gw = build_default_gateway(Settings(AGENT_BRIDGE_TOKEN="tok"))
    ids = {p.id for p in gw.list_providers()}
    assert {"codex", "anthropic"} <= ids
    assert gw.is_agent_runtime("codex")
    assert gw.is_agent_runtime("anthropic")
