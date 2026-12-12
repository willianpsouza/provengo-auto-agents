-- 0002_projects: local project registry + onboarding profile (§ Projects feature).
-- A project points at a host directory under the agent-bridge PROJECTS_ROOT. An onboarding
-- agent investigates it and stores a capability profile describing how the platform can
-- interact with the project. Workflow runs can be tagged with the project they target.

CREATE TABLE IF NOT EXISTS projects (
    id           UUID PRIMARY KEY,
    name         TEXT NOT NULL,
    path         TEXT NOT NULL UNIQUE,     -- relative to PROJECTS_ROOT on the host
    status       TEXT NOT NULL DEFAULT 'registered',  -- registered | onboarding | onboarded | error
    languages    TEXT[] NOT NULL DEFAULT '{}',
    frameworks   TEXT[] NOT NULL DEFAULT '{}',
    build_cmd    TEXT NULL,
    test_cmd     TEXT NULL,
    entrypoints  TEXT[] NOT NULL DEFAULT '{}',
    summary      TEXT NULL,
    profile      JSONB NOT NULL DEFAULT '{}'::jsonb,   -- full onboarding output
    onboarded_by TEXT NULL,                            -- provider/runtime that onboarded
    onboarded_at TIMESTAMPTZ NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects (status);

-- Tag executions with the project they targeted (nullable; existing rows unaffected).
ALTER TABLE executions ADD COLUMN IF NOT EXISTS project_id UUID NULL
    REFERENCES projects(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_executions_project ON executions (project_id);
