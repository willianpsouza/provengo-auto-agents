"""Investigator sink (ADR-0004): the single DB writer, as an in-process NATS
consumer on the API.

Probes publish ``paa.project.fact.<kind>`` on NATS; this consumer subscribes to
``paa.project.fact.*`` in the queue group ``sink`` (so several API workers, or a
stray extra consumer, share the load — each fact lands once) and persists each
fact through the data layer on a *pooled* connection. No HTTP hop, one Python
owner of the schema, and no connect-per-fact: the write path a developer with
hundreds of projects leans on.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import nats
from psycopg_pool import AsyncConnectionPool

from provengo.observability import metrics
from provengo.observability.logging import get_logger
from provengo.persistence.repositories import project_facts as fact_repo
from provengo.settings import Settings

log = get_logger("sink")

_SUBJECT = "paa.project.fact.*"
_QUEUE = "sink"


async def _handle(pool: AsyncConnectionPool, data: bytes) -> None:
    """Parse one fact message and upsert it. Bad messages are dropped, not fatal."""
    try:
        f: dict[str, Any] = json.loads(data)
    except (ValueError, TypeError):
        log.warning("sink.bad_json")
        return
    path = f.get("path")
    kind = f.get("kind")
    if not path or not kind:
        return
    async with pool.connection() as conn:
        await fact_repo.upsert_fact_conn(
            conn, path, kind, f.get("project"), f.get("data") or {}, f.get("ts"))
    metrics.facts_ingested_total.labels(kind=kind).inc()


async def run(settings: Settings, stop: asyncio.Event) -> None:
    """Run the sink until ``stop`` is set. Owns its NATS connection and DB pool;
    survives NATS blips (infinite reconnect) and tears both down on exit."""
    pool = AsyncConnectionPool(
        conninfo=settings.database_url, min_size=1, max_size=4,
        kwargs={"autocommit": True}, open=False,
    )
    await pool.open()
    nc = await nats.connect(
        settings.nats_url, name="paa-api-sink",
        max_reconnect_attempts=-1, reconnect_time_wait=2,
    )

    async def _cb(msg: nats.aio.msg.Msg) -> None:
        try:
            await _handle(pool, msg.data)
        except Exception:  # noqa: BLE001 — one bad fact must not kill the subscriber
            log.exception("sink.upsert_failed")

    sub = await nc.subscribe(_SUBJECT, queue=_QUEUE, cb=_cb)
    log.info("sink.up", nats=settings.nats_url, subject=_SUBJECT, queue=_QUEUE)
    try:
        await stop.wait()
    finally:
        await sub.unsubscribe()
        await nc.drain()
        await pool.close()
        log.info("sink.down")
