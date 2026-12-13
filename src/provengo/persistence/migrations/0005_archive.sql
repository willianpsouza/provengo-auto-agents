-- 0005_archive: mark a project archived so the investigator stops probing its directory.
-- Archived is orthogonal to status (an onboarded project can be archived); the mapper skips
-- archived directories, so no discovered/refresh event is published and no probe runs for them.
ALTER TABLE projects ADD COLUMN IF NOT EXISTS archived BOOLEAN NOT NULL DEFAULT false;
CREATE INDEX IF NOT EXISTS idx_projects_archived ON projects (archived);
