"""Artifact store (§17, §19). Content kept on disk; referenced by id/path/sha256."""
from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import uuid4

import psycopg

from provengo.engine.state import ArtifactRef
from provengo.observability.logging import get_logger

log = get_logger("artifacts")


class ArtifactStore:
    def __init__(self, database_url: str, root: str = "/app/artifacts") -> None:
        self.database_url = database_url
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    async def put(
        self, execution_id: str | None, kind: str, filename: str, content: str
    ) -> ArtifactRef:
        art_id = str(uuid4())
        sha = hashlib.sha256(content.encode()).hexdigest()
        dest_dir = self.root / art_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        path = dest_dir / filename
        path.write_text(content)
        async with await psycopg.AsyncConnection.connect(
            self.database_url, autocommit=True
        ) as conn:
            await conn.execute(
                "INSERT INTO artifacts (id, execution_id, kind, path, sha256) "
                "VALUES (%s,%s,%s,%s,%s)",
                (art_id, execution_id, kind, str(path), sha),
            )
        log.info("artifact.put", id=art_id, kind=kind, sha256=sha[:12])
        return ArtifactRef(id=art_id, path=str(path), sha256=sha, kind=kind)
