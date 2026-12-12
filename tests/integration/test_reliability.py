"""Reliability: idempotent persistence + restart recovery of checkpoints (§13, §18).

Needs the Postgres service. Skips if DATABASE_URL is unreachable.
"""
import uuid

import psycopg
import pytest

from provengo.engine.state import new_execution_state
from provengo.persistence.repositories import executions as exe_repo
from provengo.settings import get_settings


def _db_ok(url: str) -> bool:
    try:
        with psycopg.connect(url, connect_timeout=3):
            return True
    except Exception:
        return False


@pytest.mark.asyncio
async def test_record_start_is_idempotent():
    s = get_settings()
    if not _db_ok(s.database_url):
        pytest.skip("database unreachable")
    st = new_execution_state("reliability-test", "req")
    st["execution_id"] = str(uuid.uuid4())
    # Replaying start must not create duplicates (ON CONFLICT DO NOTHING).
    await exe_repo.record_start(s.database_url, st)
    await exe_repo.record_start(s.database_url, st)
    with psycopg.connect(s.database_url) as conn:
        n = conn.execute(
            "SELECT count(*) FROM executions WHERE execution_id=%s",
            (st["execution_id"],),
        ).fetchone()[0]
    assert n == 1


@pytest.mark.asyncio
async def test_finish_updates_status():
    s = get_settings()
    if not _db_ok(s.database_url):
        pytest.skip("database unreachable")
    st = new_execution_state("reliability-test", "req")
    st["execution_id"] = str(uuid.uuid4())
    await exe_repo.record_start(s.database_url, st)
    st["status"] = "COMPLETED"
    await exe_repo.record_finish(s.database_url, st)
    got = await exe_repo.get_execution(s.database_url, st["execution_id"])
    assert got is not None
    assert got["status"] == "COMPLETED"
