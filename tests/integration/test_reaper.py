"""Execution reaper: stale PENDING/RUNNING are failed; fresh and AWAITING_APPROVAL are spared.

Needs the Postgres service. Skips if DATABASE_URL is unreachable.
"""
import uuid

import psycopg
import pytest

from provengo.persistence.repositories import executions as exe_repo
from provengo.settings import get_settings


def _db_ok(url: str) -> bool:
    try:
        with psycopg.connect(url, connect_timeout=3):
            return True
    except Exception:
        return False


def _mk(url: str, status: str, age_seconds: int) -> str:
    """Insert an execution in `status`, then backdate updated_at by age_seconds."""
    eid = str(uuid.uuid4())
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO executions (execution_id, workflow_id, status, requirement) "
            "VALUES (%s,'reaper-test',%s,'req')",
            (eid, status),
        )
        conn.execute(
            "UPDATE executions SET updated_at = now() - make_interval(secs => %s) "
            "WHERE execution_id=%s",
            (float(age_seconds), eid),
        )
    return eid


@pytest.mark.asyncio
async def test_reaper_fails_only_stale_non_hitl():
    s = get_settings()
    if not _db_ok(s.database_url):
        pytest.skip("database unreachable")

    old_pending = _mk(s.database_url, "PENDING", 7200)          # 2h old → reap
    old_running = _mk(s.database_url, "RUNNING", 7200)          # 2h old → reap
    fresh_pending = _mk(s.database_url, "PENDING", 0)           # just now → spare
    old_hitl = _mk(s.database_url, "AWAITING_APPROVAL", 7200)   # old but HITL → spare
    created = (old_pending, old_running, fresh_pending, old_hitl)

    try:
        reaped = await exe_repo.fail_stale(s.database_url, ttl_seconds=60)

        assert old_pending in reaped
        assert old_running in reaped
        assert fresh_pending not in reaped
        assert old_hitl not in reaped

        def status_of(eid: str) -> str:
            with psycopg.connect(s.database_url) as conn:
                return conn.execute(
                    "SELECT status FROM executions WHERE execution_id=%s", (eid,)
                ).fetchone()[0]

        assert status_of(old_pending) == "FAILED"
        assert status_of(old_running) == "FAILED"
        assert status_of(fresh_pending) == "PENDING"
        assert status_of(old_hitl) == "AWAITING_APPROVAL"

        # a timeout event is recorded for each reaped run
        with psycopg.connect(s.database_url) as conn:
            n = conn.execute(
                "SELECT count(*) FROM execution_events "
                "WHERE execution_id=%s AND event_type='execution.timeout'",
                (old_pending,),
            ).fetchone()[0]
        assert n == 1
    finally:
        with psycopg.connect(s.database_url, autocommit=True) as conn:
            for eid in created:
                conn.execute("DELETE FROM execution_events WHERE execution_id=%s", (eid,))
                conn.execute("DELETE FROM executions WHERE execution_id=%s", (eid,))
