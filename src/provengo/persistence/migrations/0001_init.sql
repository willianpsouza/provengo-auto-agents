-- 0001_init: core metadata tables (§18). LangGraph checkpoints are managed separately
-- by the Postgres checkpointer (.setup()). These are platform domain tables.

CREATE TABLE IF NOT EXISTS executions (
    execution_id      UUID PRIMARY KEY,
    workflow_id       TEXT NOT NULL,
    workflow_version  TEXT NOT NULL DEFAULT '1.0.0',
    parent_execution_id UUID NULL,
    status            TEXT NOT NULL,
    sensitivity       TEXT NOT NULL DEFAULT 'CONFIDENTIAL',
    requirement       TEXT NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_executions_workflow ON executions (workflow_id);
CREATE INDEX IF NOT EXISTS idx_executions_status   ON executions (status);

CREATE TABLE IF NOT EXISTS execution_events (
    id            BIGSERIAL PRIMARY KEY,
    execution_id  UUID NOT NULL REFERENCES executions(execution_id) ON DELETE CASCADE,
    ts            TIMESTAMPTZ NOT NULL DEFAULT now(),
    correlation_id TEXT NULL,
    agent_id      TEXT NULL,
    provider_id   TEXT NULL,
    model_id      TEXT NULL,
    event_type    TEXT NOT NULL,
    duration_ms   DOUBLE PRECISION NULL,
    status        TEXT NULL,
    payload       JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_events_exec ON execution_events (execution_id, ts);

CREATE TABLE IF NOT EXISTS agent_configs (
    agent_id    TEXT NOT NULL,
    version     TEXT NOT NULL,
    definition  JSONB NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (agent_id, version)
);

CREATE TABLE IF NOT EXISTS artifacts (
    id           TEXT PRIMARY KEY,
    execution_id UUID NULL REFERENCES executions(execution_id) ON DELETE SET NULL,
    kind         TEXT NOT NULL,
    path         TEXT NOT NULL,
    sha256       TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS approvals (
    id           BIGSERIAL PRIMARY KEY,
    execution_id UUID NOT NULL REFERENCES executions(execution_id) ON DELETE CASCADE,
    kind         TEXT NOT NULL,
    decision     TEXT NOT NULL DEFAULT 'pending',
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at   TIMESTAMPTZ NULL
);

CREATE TABLE IF NOT EXISTS evaluations (
    id            BIGSERIAL PRIMARY KEY,
    task_category TEXT NOT NULL,
    provider_id   TEXT NOT NULL,
    model_id      TEXT NOT NULL,
    agent_id      TEXT NULL,
    metrics       JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
