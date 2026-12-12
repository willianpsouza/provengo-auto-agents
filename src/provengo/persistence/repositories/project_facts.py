"""Project-fact persistence (ADR-0004). The sink upserts; the API reads/joins by name."""
from __future__ import annotations

from typing import Any

import psycopg
from psycopg.types.json import Jsonb


async def _conn(database_url: str) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(database_url, autocommit=True)


async def upsert_fact(database_url: str, path: str, kind: str, name: str | None,
                      data: dict[str, Any], observed_at: str | None) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "INSERT INTO project_facts (path, kind, name, data, observed_at) "
            "VALUES (%s,%s,%s,%s,%s) "
            "ON CONFLICT (path, kind) DO UPDATE SET "
            "data=EXCLUDED.data, name=EXCLUDED.name, observed_at=EXCLUDED.observed_at, "
            "updated_at=now()",
            (path, kind, name, Jsonb(data), observed_at),
        )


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
