"""Provider gateway (§9, §16). Registry + capability-aware selection + safety gates."""
from __future__ import annotations

from provengo.observability.logging import get_logger
from provengo.providers.base import (
    AgentProvider,
    BaseProvider,
    BillingMode,
    HealthStatus,
    ModelProvider,
)
from provengo.settings import Settings

log = get_logger("gateway")


class ProviderGateway:
    """Central registry. Extensible: register providers without touching the engine."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._providers: dict[str, BaseProvider] = {}

    def register(self, provider: BaseProvider) -> None:
        self._providers[provider.id] = provider
        log.info("provider.registered", provider_id=provider.id,
                 kind=provider.kind.value, billing=provider.billing_mode.value)

    def get(self, provider_id: str) -> BaseProvider:
        return self._providers[provider_id]

    def list_providers(self) -> list[BaseProvider]:
        return list(self._providers.values())

    def model_provider(self, provider_id: str) -> ModelProvider:
        p = self._providers[provider_id]
        if not isinstance(p, ModelProvider):
            raise TypeError(f"{provider_id} is not a model provider")
        return p

    def agent_provider(self, provider_id: str) -> AgentProvider:
        p = self._providers[provider_id]
        if not isinstance(p, AgentProvider):
            raise TypeError(f"{provider_id} is not an agent runtime provider")
        return p

    def is_agent_runtime(self, provider_id: str) -> bool:
        return isinstance(self._providers.get(provider_id), AgentProvider)

    async def health_all(self) -> dict[str, HealthStatus]:
        out: dict[str, HealthStatus] = {}
        for pid, p in self._providers.items():
            try:
                out[pid] = await p.health()
            except Exception as exc:  # noqa: BLE001
                out[pid] = HealthStatus(healthy=False, detail=str(exc))
        return out

    def assert_external_allowed(self, provider_id: str) -> None:
        """Hard gate (§8, §34): never silently bill paid API or send external data."""
        p = self._providers[provider_id]
        if p.billing_mode == BillingMode.API_BILLED and not self._settings.allow_paid_api:
            raise PermissionError(
                f"Paid API '{provider_id}' blocked: set ALLOW_PAID_API=true to authorize."
            )

    def default_local_provider_id(self) -> str:
        for pid, p in self._providers.items():
            if p.billing_mode == BillingMode.LOCAL:
                return pid
        raise RuntimeError("no local provider registered")


def build_default_gateway(settings: Settings) -> ProviderGateway:
    """Wire providers from settings. Local Llama always on; externals only if keyed."""
    from provengo.providers.llama import LlamaProvider

    gw = ProviderGateway(settings)
    gw.register(LlamaProvider(base_url=settings.ollama_base_url, provider_id="llama"))

    # Agent-runtime providers (subscription CLIs via host bridge). Registered when a
    # bridge token is configured; no API keys, no paid billing (BillingMode.SUBSCRIPTION).
    if settings.agent_bridge_token:
        from provengo.providers.agent_runtime import (
            build_claude_provider,
            build_codex_provider,
        )

        if settings.enable_codex:
            gw.register(build_codex_provider(settings.agent_bridge_url,
                                             settings.agent_bridge_token))
        if settings.enable_anthropic_agent:
            gw.register(build_claude_provider(settings.agent_bridge_url,
                                              settings.agent_bridge_token))

    # External model providers (OpenAI/Anthropic API) registered only when a key is
    # present; otherwise unsupported (PROVIDERS.md). No silent billing.
    return gw
