"""Version history repository."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.database.db import Database
from app.database.models import ProjectVersion


def jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    return value


def snapshot_from(obj: Any, fields: tuple[str, ...]) -> dict:
    return {field: jsonable(getattr(obj, field)) for field in fields}


class VersionRepository:
    def __init__(self, db: Database):
        self.db = db

    def record(
        self,
        entity_type: str,
        entity_id: str,
        version: int,
        snapshot: dict,
        note: str = "",
    ) -> ProjectVersion:
        with self.db.session() as session:
            row = ProjectVersion(
                entity_type=entity_type,
                entity_id=entity_id,
                version=version,
                snapshot_json=snapshot,
                note=note,
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def list_for(self, entity_type: str, entity_id: str) -> list[ProjectVersion]:
        with self.db.session() as session:
            rows = (
                session.query(ProjectVersion)
                .filter(
                    ProjectVersion.entity_type == entity_type,
                    ProjectVersion.entity_id == entity_id,
                )
                .order_by(ProjectVersion.version.desc(), ProjectVersion.created_at.desc())
                .all()
            )
            for row in rows:
                session.expunge(row)
            return rows

    def get(self, version_id: str) -> ProjectVersion | None:
        with self.db.session() as session:
            row = session.get(ProjectVersion, version_id)
            if row is not None:
                session.expunge(row)
            return row
