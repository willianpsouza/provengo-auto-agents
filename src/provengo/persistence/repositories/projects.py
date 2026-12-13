"""Project registry persistence (Projects feature). Async psycopg."""
from __future__ import annotations

import uuid
from typing import Any

import psycopg
from psycopg.types.json import Jsonb


async def _conn(database_url: str) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(database_url, autocommit=True)


async def create_project(database_url: str, name: str, path: str) -> dict:
    pid = str(uuid.uuid4())
    async with await _conn(database_url) as conn:
        await conn.execute(
            "INSERT INTO projects (id, name, path, status) VALUES (%s,%s,%s,'registered') "
            "ON CONFLICT (path) DO NOTHING",
            (pid, name, path),
        )
        cur = await conn.execute(
            "SELECT id, name, path, status FROM projects WHERE path=%s", (path,))
        row = await cur.fetchone()
        cols = [d.name for d in cur.description]
    return dict(zip(cols, row, strict=True))


_SELECT = (
    "id, name, path, status, archived, languages, frameworks, build_cmd, test_cmd, entrypoints, "
    "summary, onboarded_by, onboarded_at, created_at, updated_at, "
    "EXISTS(SELECT 1 FROM virtue_trees v WHERE v.project_id = projects.id) AS has_virtue_tree"
)


async def list_projects(database_url: str) -> list[dict]:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            f"SELECT {_SELECT} FROM projects ORDER BY created_at DESC")  # noqa: S608
        rows = await cur.fetchall()
        cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in rows]


async def get_project(database_url: str, project_id: str) -> dict | None:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            f"SELECT {_SELECT}, profile FROM projects WHERE id=%s", (project_id,))  # noqa: S608
        row = await cur.fetchone()
        cols = [d.name for d in cur.description]
    return dict(zip(cols, row, strict=True)) if row else None


async def set_status(database_url: str, project_id: str, status: str) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "UPDATE projects SET status=%s, updated_at=now() WHERE id=%s",
            (status, project_id))


async def set_archived(database_url: str, project_id: str, archived: bool) -> bool:
    """Toggle a project's archived flag. Returns True if a row was updated."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "UPDATE projects SET archived=%s, updated_at=now() WHERE id=%s",
            (archived, project_id))
        return cur.rowcount > 0


async def archived_names(database_url: str) -> list[str]:
    """Directory names of archived projects — the investigator mapper skips these so no probe
    runs for them. `name` equals the directory name under PROJECTS_ROOT."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute("SELECT name FROM projects WHERE archived = true")
        return [r[0] for r in await cur.fetchall()]


async def save_capability(database_url: str, project_id: str, profile: dict[str, Any]) -> None:
    """Populate the capability columns from an investigator-derived profile WITHOUT
    touching status / onboarded_by / onboarded_at — used to backfill projects that were
    light-imported (virtue tree only) and never ran the heavy onboarding agent."""
    async with await _conn(database_url) as conn:
        await conn.execute(
            "UPDATE projects SET languages=%s, frameworks=%s, build_cmd=%s, test_cmd=%s, "
            "summary=COALESCE(%s, summary), "
            "profile=COALESCE(profile, '{}'::jsonb) || %s, updated_at=now() WHERE id=%s",
            (
                list(profile.get("languages") or []),
                list(profile.get("frameworks") or []),
                profile.get("build_cmd"),
                profile.get("test_cmd"),
                profile.get("summary"),
                Jsonb({"capability_from_facts": profile}),
                project_id,
            ),
        )


async def save_onboarding(database_url: str, project_id: str, profile: dict[str, Any],
                          onboarded_by: str) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "UPDATE projects SET status='onboarded', languages=%s, frameworks=%s, "
            "build_cmd=%s, test_cmd=%s, entrypoints=%s, summary=%s, profile=%s, "
            "onboarded_by=%s, onboarded_at=now(), updated_at=now() WHERE id=%s",
            (
                list(profile.get("languages") or []),
                list(profile.get("frameworks") or []),
                profile.get("build_cmd"),
                profile.get("test_cmd"),
                list(profile.get("entrypoints") or []),
                profile.get("summary"),
                Jsonb(profile),
                onboarded_by,
                project_id,
            ),
        )
