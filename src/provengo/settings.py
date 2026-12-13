"""Central configuration (§6, §8, §26). Env-driven, validated, secrets never logged."""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # Core
    env: str = Field(default="development", alias="PROVENGO_ENV")
    log_level: str = Field(default="INFO", alias="PROVENGO_LOG_LEVEL")
    log_json: bool = Field(default=True, alias="PROVENGO_LOG_JSON")

    # Persistence
    database_url: str = Field(
        default="postgresql://provengo:provengo_local_dev@postgres:5432/provengo",
        alias="DATABASE_URL",
    )

    # Investigator bus (ADR-0004). The sink is an in-API NATS consumer: it
    # subscribes to project facts and persists them through the data layer with a
    # pooled connection — no HTTP hop, one Python owner of the schema.
    nats_url: str = Field(default="nats://nats:4222", alias="NATS_URL")
    investigator_sink_enabled: bool = Field(default=True,
                                            alias="INVESTIGATOR_SINK_ENABLED")

    # API
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8100, alias="API_PORT")
    api_allowed_hosts: str = Field(default="localhost,127.0.0.1", alias="API_ALLOWED_HOSTS")

    # Local Llama (Ollama on host)
    ollama_base_url: str = Field(default="http://host.docker.internal:11434", alias="OLLAMA_BASE_URL")
    llama_default_model: str = Field(default="qwen2.5:14b", alias="LLAMA_DEFAULT_MODEL")
    llama_classifier_model: str = Field(default="qwen2.5:14b", alias="LLAMA_CLASSIFIER_MODEL")
    llama_embed_model: str = Field(default="nomic-embed-text", alias="LLAMA_EMBED_MODEL")

    # External providers (disabled by default)
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")

    # Hard safety gates (§8, §34)
    allow_paid_api: bool = Field(default=False, alias="ALLOW_PAID_API")
    allow_external_data: bool = Field(default=False, alias="ALLOW_EXTERNAL_DATA")

    # Agent runtimes (subscription CLIs via host agent-bridge)
    codex_cli_path: str = Field(default="", alias="CODEX_CLI_PATH")
    claude_cli_path: str = Field(default="", alias="CLAUDE_CLI_PATH")
    agent_bridge_url: str = Field(default="http://host.docker.internal:8765",
                                  alias="AGENT_BRIDGE_URL")
    agent_bridge_token: str = Field(default="", alias="AGENT_BRIDGE_TOKEN")
    enable_codex: bool = Field(default=True, alias="ENABLE_CODEX")
    enable_anthropic_agent: bool = Field(default=True, alias="ENABLE_ANTHROPIC_AGENT")

    # Execution reaper (§13 reliability): a background sweep fails executions left PENDING/RUNNING
    # past the TTL — a crashed/abandoned run never calls record_finish, so its row sits PENDING
    # forever. AWAITING_APPROVAL (HITL) is never reaped: it may legitimately wait for a human.
    reaper_enabled: bool = Field(default=True, alias="REAPER_ENABLED")
    execution_ttl_seconds: int = Field(default=1800, alias="EXECUTION_TTL_SECONDS")
    reaper_interval_seconds: int = Field(default=60, alias="REAPER_INTERVAL_SECONDS")

    # Observability (external telemetry off by default, §23)
    otel_enabled: bool = Field(default=False, alias="OTEL_ENABLED")
    otel_exporter_otlp_endpoint: str = Field(default="", alias="OTEL_EXPORTER_OTLP_ENDPOINT")
    prometheus_enabled: bool = Field(default=True, alias="PROMETHEUS_ENABLED")
    langsmith_tracing: bool = Field(default=False, alias="LANGSMITH_TRACING")

    @property
    def allowed_hosts(self) -> list[str]:
        return [h.strip() for h in self.api_allowed_hosts.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
