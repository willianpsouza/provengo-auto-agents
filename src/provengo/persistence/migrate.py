"""Idempotent SQL migrations (§18). Applies files in persistence/migrations/ in order."""
from __future__ import annotations

from pathlib import Path

import psycopg

from provengo.observability.logging import configure_logging, get_logger
from provengo.settings import get_settings

log = get_logger("migrate")
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "  id TEXT PRIMARY KEY,"
        "  applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )


def applied(conn: psycopg.Connection) -> set[str]:
    _ensure_table(conn)
    return {row[0] for row in conn.execute("SELECT id FROM schema_migrations")}


def run() -> None:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    done: set[str] = set()
    with psycopg.connect(s.database_url, autocommit=False) as conn:
        done = applied(conn)
        for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
            mid = sql_file.stem
            if mid in done:
                continue
            log.info("migration.apply", id=mid)
            with conn.transaction():
                conn.execute(sql_file.read_text())  # type: ignore[arg-type]
                conn.execute("INSERT INTO schema_migrations (id) VALUES (%s)", (mid,))
        log.info("migration.complete", applied=len(done))


if __name__ == "__main__":
    run()
