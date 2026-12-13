"""Execution + event persistence (§18). Async psycopg; used by runners and API."""
from __future__ import annotations

from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from provengo.engine.state import ExecutionState


async def _conn(database_url: str) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(database_url, autocommit=True)


async def record_start(database_url: str, state: ExecutionState) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "INSERT INTO executions (execution_id, workflow_id, workflow_version, "
            "status, sensitivity, requirement) VALUES (%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (execution_id) DO NOTHING",
            (state["execution_id"], state["workflow_id"],
             state.get("workflow_version", "1.0.0"), state.get("status", "RUNNING"),
             state.get("sensitivity", "CONFIDENTIAL"), state.get("requirement", "")),
        )


async def record_finish(database_url: str, state: ExecutionState) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "UPDATE executions SET status=%s, updated_at=now() WHERE execution_id=%s",
            (state.get("status", "COMPLETED"), state["execution_id"]),
        )


async def fail_stale(database_url: str, ttl_seconds: float) -> list[str]:
    """Fail executions stuck in PENDING/RUNNING longer than the TTL (crashed/abandoned runs that
    never called record_finish). AWAITING_APPROVAL is excluded — a HITL pause may wait for a human.
    Returns the reaped execution_ids and records an 'execution.timeout' event for each."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "UPDATE executions SET status='FAILED', updated_at=now() "
            "WHERE status IN ('PENDING','RUNNING') "
            "AND updated_at < now() - make_interval(secs => %s) "
            "RETURNING execution_id",
            (float(ttl_seconds),),
        )
        ids = [str(r[0]) for r in await cur.fetchall()]
        for eid in ids:
            await conn.execute(
                "INSERT INTO execution_events (execution_id, event_type, status, payload) "
                "VALUES (%s,'execution.timeout','FAILED',%s)",
                (eid, Jsonb({"reason": "reaped: stale past TTL", "ttl_seconds": ttl_seconds})),
            )
    return ids


async def record_event(
    database_url: str, execution_id: str, event_type: str, **fields: Any
) -> None:
    async with await _conn(database_url) as conn:
        await conn.execute(
            "INSERT INTO execution_events (execution_id, event_type, agent_id, "
            "provider_id, model_id, duration_ms, status, payload) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (execution_id, event_type, fields.get("agent_id"), fields.get("provider_id"),
             fields.get("model_id"), fields.get("duration_ms"), fields.get("status"),
             Jsonb(fields.get("payload", {}))),
        )


async def list_executions(database_url: str, limit: int = 50, offset: int = 0) -> list[dict]:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT execution_id, workflow_id, status, sensitivity, requirement, "
            "created_at, updated_at FROM executions ORDER BY created_at DESC "
            "LIMIT %s OFFSET %s", (limit, offset),
        )
        rows = await cur.fetchall()
        cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in rows]


async def get_execution(database_url: str, execution_id: str) -> dict | None:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT execution_id, workflow_id, status, sensitivity, requirement, "
            "created_at, updated_at FROM executions WHERE execution_id=%s", (execution_id,),
        )
        row = await cur.fetchone()
        cols = [d.name for d in cur.description]
        if row is None:
            return None
        exe = dict(zip(cols, row, strict=True))
        ev = await conn.execute(
            "SELECT ts, event_type, agent_id, provider_id, model_id, duration_ms, status "
            "FROM execution_events WHERE execution_id=%s ORDER BY ts", (execution_id,),
        )
        evcols = [d.name for d in ev.description]
        exe["events"] = [dict(zip(evcols, r, strict=True)) for r in await ev.fetchall()]
        art = await conn.execute(
            "SELECT id, kind, path, sha256, created_at FROM artifacts "
            "WHERE execution_id=%s ORDER BY created_at", (execution_id,),
        )
        acols = [d.name for d in art.description]
        exe["artifacts"] = [dict(zip(acols, r, strict=True)) for r in await art.fetchall()]
    return exe


async def list_events_after(database_url: str, after_id: int, limit: int = 100) -> list[dict]:
    """Global event feed (across executions) with id > after_id, for live streaming."""
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT id, execution_id, ts, event_type, agent_id, provider_id, model_id, "
            "status FROM execution_events WHERE id > %s ORDER BY id LIMIT %s",
            (after_id, limit),
        )
        rows = await cur.fetchall()
        cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in rows]


async def max_event_id(database_url: str) -> int:
    async with await _conn(database_url) as conn:
        cur = await conn.execute("SELECT COALESCE(MAX(id), 0) FROM execution_events")
        row = await cur.fetchone()
    return int(row[0]) if row else 0


async def set_execution_project(database_url: str, execution_id: str, project_id: str) -> None:
    """Tag an execution with the project it targeted (set after the run starts)."""
    async with await _conn(database_url) as conn:
        await conn.execute(
            "UPDATE executions SET project_id=%s WHERE execution_id=%s",
            (project_id, execution_id),
        )


async def list_project_executions(database_url: str, project_id: str,
                                  limit: int = 50) -> list[dict]:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT execution_id, workflow_id, status, requirement, created_at "
            "FROM executions WHERE project_id=%s ORDER BY created_at DESC LIMIT %s",
            (project_id, limit),
        )
        rows = await cur.fetchall()
        cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in rows]


async def get_artifact_meta(database_url: str, artifact_id: str) -> dict | None:
    async with await _conn(database_url) as conn:
        cur = await conn.execute(
            "SELECT id, kind, path, sha256 FROM artifacts WHERE id=%s", (artifact_id,),
        )
        row = await cur.fetchone()
        cols = [d.name for d in cur.description]
    return dict(zip(cols, row, strict=True)) if row else None
