-- 0003_virtue_tree: Virtue Tree v2.1 decision-health model per project.
-- The full tree document (schema v2.0.0: growth, seeds, roots, trunk, branches, flowers,
-- healthy_fruits, rotten_fruits, dead_branches, fallen_leaves, scoring) is stored as JSONB,
-- recomputed by the engine on run start/finish. One row per project.

CREATE TABLE IF NOT EXISTS virtue_trees (
    project_id  UUID PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    tree        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
