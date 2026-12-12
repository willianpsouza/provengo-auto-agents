-- 0004_project_facts: facts produced by the investigation probe framework (ADR-0004).
-- Keyed by directory path under the projects root, so facts exist for any scanned directory,
-- registered as a project or not. The sink is the single writer; the API joins on projects.path.

CREATE TABLE IF NOT EXISTS project_facts (
    path        TEXT NOT NULL,
    kind        TEXT NOT NULL,
    name        TEXT,
    data        JSONB NOT NULL DEFAULT '{}'::jsonb,
    observed_at TIMESTAMPTZ,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (path, kind)
);

-- projects.path stores the directory name (relative to the projects root); the sink sends the
-- same name alongside the absolute path, so the API joins facts to projects on name.
CREATE INDEX IF NOT EXISTS project_facts_name_idx ON project_facts (name);

