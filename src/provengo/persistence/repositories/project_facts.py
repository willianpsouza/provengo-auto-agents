"""Project-fact persistence (ADR-0004). The sink upserts; the API reads/joins by name."""
from __future__ import annotations

from typing import Any

import psycopg
from psycopg.types.json import Jsonb


async def _conn(database_url: str) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(database_url, autocommit=True)


_UPSERT_SQL = (
    "INSERT INTO project_facts (path, kind, name, data, observed_at) "
    "VALUES (%s,%s,%s,%s,%s) "
    "ON CONFLICT (path, kind) DO UPDATE SET "
    "data=EXCLUDED.data, name=EXCLUDED.name, observed_at=EXCLUDED.observed_at, "
    "updated_at=now()"
)


async def upsert_fact_conn(conn: psycopg.AsyncConnection, path: str, kind: str,
                           name: str | None, data: dict[str, Any],
                           observed_at: str | None) -> None:
    """Upsert on a caller-owned connection — lets the sink reuse a pooled
    connection instead of opening one per fact."""
    await conn.execute(_UPSERT_SQL, (path, kind, name, Jsonb(data), observed_at))


async def upsert_fact(database_url: str, path: str, kind: str, name: str | None,
                      data: dict[str, Any], observed_at: str | None) -> None:
    async with await _conn(database_url) as conn:
        await upsert_fact_conn(conn, path, kind, name, data, observed_at)


async def facts_for_name(database_url: str, name: str) -> dict[str, Any]:
    """All facts for a project directory name -> {kind: data}."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT kind, data FROM project_facts WHERE name=%s", (name,))
        rows = await cur.fetchall()
    return dict(rows)


async def all_facts_by_name(database_url: str) -> dict[str, dict[str, Any]]:
    """Every fact grouped by project name -> {name: {kind: data}}."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT name, kind, data FROM project_facts WHERE name IS NOT NULL")
        rows = await cur.fetchall()
    out: dict[str, dict[str, Any]] = {}
    for name, kind, data in rows:
        out.setdefault(name, {})[kind] = data
    return out


async def stats(database_url: str) -> dict[str, Any]:
    """Aggregate counts for the monitoring surface: how many projects the
    investigator tracks, how many facts it has written, the per-kind spread,
    and when the last fact landed. Cheap enough to poll from a dashboard."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT count(*) AS facts, count(DISTINCT path) AS projects, "
            "max(updated_at) AS last_ingest FROM project_facts")
        facts, projects, last_ingest = (await cur.fetchone())
        cur = await conn.execute(
            "SELECT kind, count(*) FROM project_facts GROUP BY kind ORDER BY kind")
        by_kind = dict(await cur.fetchall())
    return {
        "facts_total": int(facts or 0),
        "projects_tracked": int(projects or 0),
        "last_ingest_at": last_ingest.isoformat() if last_ingest else None,
        "facts_by_kind": by_kind,
    }


async def db_connections(database_url: str) -> dict[str, int]:
    """Postgres connection usage vs. the server cap — the ceiling the per-fact
    connect pattern pushes against when a developer has hundreds of projects."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute("SELECT count(*) FROM pg_stat_activity")
        (used,) = await cur.fetchone()
        cur = await conn.execute("SELECT setting::int FROM pg_settings "
                                 "WHERE name='max_connections'")
        (cap,) = await cur.fetchone()
    return {"used": int(used), "max": int(cap)}
