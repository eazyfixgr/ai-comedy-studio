"""Character repository with version snapshots."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import Character, ProjectVersion, Reference, utcnow
from app.database.repositories.versions import VersionRepository, snapshot_from

SNAPSHOT_FIELDS = (
    "name",
    "series_id",
    "description",
    "default_outfit",
    "style_rules",
    "locked_attributes",
    "forbidden_changes",
    "status",
    "voice_provider",
    "voice_id",
    "voice_model",
    "voice_language",
    "voice_params",
)


class CharacterRepository:
    def __init__(self, db: Database):
        self.db = db
        self.versions = VersionRepository(db)

    def list(self, series_id: str | None = None, search: str = "") -> list[Character]:
        with self.db.session() as session:
            query = session.query(Character)
            if series_id:
                query = query.filter(Character.series_id == series_id)
            if search.strip():
                like = f"%{search.strip()}%"
                query = query.filter(
                    Character.name.ilike(like) | Character.description.ilike(like)
                )
            rows = query.order_by(Character.updated_at.desc()).all()
            for row in rows:
                session.expunge(row)
            return rows

    def get(self, character_id: str) -> Character | None:
        with self.db.session() as session:
            row = session.get(Character, character_id)
            if row is not None:
                session.expunge(row)
            return row

    def create(
        self,
        name: str,
        series_id: str | None = None,
        description: str = "",
        default_outfit: str = "",
        style_rules: str = "",
        locked_attributes: list | None = None,
        forbidden_changes: list | None = None,
        voice_provider: str = "mock",
        voice_id: str = "",
        voice_model: str = "",
        voice_language: str = "el",
        voice_params: dict | None = None,
    ) -> Character:
        with self.db.session() as session:
            row = Character(
                name=name.strip() or "Νέος χαρακτήρας",
                series_id=series_id or None,
                description=description,
                default_outfit=default_outfit,
                style_rules=style_rules,
                locked_attributes=list(locked_attributes or []),
                forbidden_changes=list(forbidden_changes or []),
                voice_provider=voice_provider,
                voice_id=voice_id,
                voice_model=voice_model,
                voice_language=voice_language,
                voice_params=dict(voice_params or {}),
            )
            session.add(row)
            session.flush()
            session.expunge(row)
        self.versions.record(
            "character", row.id, row.version, snapshot_from(row, SNAPSHOT_FIELDS),
            note="Δημιουργία χαρακτήρα",
        )
        return row

    def update(self, character_id: str, note: str = "", **fields) -> Character | None:
        allowed = set(SNAPSHOT_FIELDS)
        with self.db.session() as session:
            row = session.get(Character, character_id)
            if row is None:
                return None
            changed = []
            for key, value in fields.items():
                if key not in allowed or value is None:
                    continue
                if key in ("locked_attributes", "forbidden_changes"):
                    value = list(value)
                if key == "series_id":
                    value = value or None
                if getattr(row, key) != value:
                    setattr(row, key, value)
                    changed.append(key)
            if not changed:
                session.expunge(row)
                return row
            row.version = int(row.version or 0) + 1
            row.updated_at = utcnow()
            session.flush()
            session.expunge(row)
        note = note or f"Ενημέρωση: {', '.join(changed)}"
        self.versions.record(
            "character", row.id, row.version, snapshot_from(row, SNAPSHOT_FIELDS), note=note
        )
        return row

    def set_status(self, character_id: str, status: str, note: str = "") -> Character | None:
        return self.update(character_id, note=note or f"Κατάσταση: {status}", status=status)

    def delete(self, character_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Character, character_id)
            if row is None:
                return
            session.query(Reference).filter(
                Reference.entity_type == "character",
                Reference.entity_id == character_id,
            ).delete(synchronize_session=False)
            session.query(ProjectVersion).filter(
                ProjectVersion.entity_type == "character",
                ProjectVersion.entity_id == character_id,
            ).delete(synchronize_session=False)
            session.delete(row)

    def restore(self, character_id: str, snapshot: dict, note: str = "Επαναφορά έκδοσης") -> Character | None:
        fields = {key: snapshot.get(key) for key in SNAPSHOT_FIELDS if key in snapshot}
        return self.update(character_id, note=note, **fields)
