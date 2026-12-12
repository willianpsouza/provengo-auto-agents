"""Virtue Tree persistence (one tree document per project). Async psycopg."""
from __future__ import annotations

from typing import Any

import psycopg
from psycopg.types.json import Jsonb


async def _conn(database_url: str) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(database_url, autocommit=True)


async def get_tree(database_url: str, project_id: str) -> dict[str, Any] | None:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT tree FROM virtue_trees WHERE project_id=%s", (project_id,))
        row = await cur.fetchone()
    return row[0] if row else None


async def upsert_tree(database_url: str, project_id: str, tree: dict[str, Any]) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "INSERT INTO virtue_trees (project_id, tree) VALUES (%s,%s) "
            "ON CONFLICT (project_id) DO UPDATE SET tree=EXCLUDED.tree, updated_at=now()",
            (project_id, Jsonb(tree)),
        )
