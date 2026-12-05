"""Prop repository with version snapshots."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import ProjectVersion, Prop, Reference, utcnow
from app.database.repositories.versions import VersionRepository, snapshot_from

SNAPSHOT_FIELDS = (
    "name",
    "series_id",
    "description",
    "prop_type",
    "style_rules",
    "locked_attributes",
    "forbidden_changes",
    "status",
)


class PropRepository:
    def __init__(self, db: Database):
        self.db = db
        self.versions = VersionRepository(db)

    def list(self, series_id: str | None = None, search: str = "") -> list[Prop]:
        with self.db.session() as session:
            query = session.query(Prop)
            if series_id:
                query = query.filter(Prop.series_id == series_id)
            if search.strip():
                like = f"%{search.strip()}%"
                query = query.filter(Prop.name.ilike(like) | Prop.description.ilike(like))
            rows = query.order_by(Prop.updated_at.desc()).all()
            for row in rows:
                session.expunge(row)
            return rows

    def get(self, prop_id: str) -> Prop | None:
        with self.db.session() as session:
            row = session.get(Prop, prop_id)
            if row is not None:
                session.expunge(row)
            return row

    def create(
        self,
        name: str,
        series_id: str | None = None,
        description: str = "",
        prop_type: str = "object",
        style_rules: str = "",
        locked_attributes: list | None = None,
        forbidden_changes: list | None = None,
    ) -> Prop:
        with self.db.session() as session:
            row = Prop(
                name=name.strip() or "Νέο αντικείμενο",
                series_id=series_id or None,
                description=description,
                prop_type=prop_type,
                style_rules=style_rules,
                locked_attributes=list(locked_attributes or []),
                forbidden_changes=list(forbidden_changes or []),
            )
            session.add(row)
            session.flush()
            session.expunge(row)
        self.versions.record(
            "prop", row.id, row.version, snapshot_from(row, SNAPSHOT_FIELDS),
            note="Δημιουργία αντικειμένου",
        )
        return row

    def update(self, prop_id: str, note: str = "", **fields) -> Prop | None:
        allowed = set(SNAPSHOT_FIELDS)
        with self.db.session() as session:
            row = session.get(Prop, prop_id)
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
            "prop", row.id, row.version, snapshot_from(row, SNAPSHOT_FIELDS), note=note
        )
        return row

    def set_status(self, prop_id: str, status: str, note: str = "") -> Prop | None:
        return self.update(prop_id, note=note or f"Κατάσταση: {status}", status=status)

    def delete(self, prop_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Prop, prop_id)
            if row is None:
                return
            session.query(Reference).filter(
                Reference.entity_type == "prop",
                Reference.entity_id == prop_id,
            ).delete(synchronize_session=False)
            session.query(ProjectVersion).filter(
                ProjectVersion.entity_type == "prop",
                ProjectVersion.entity_id == prop_id,
            ).delete(synchronize_session=False)
            session.delete(row)

    def restore(self, prop_id: str, snapshot: dict, note: str = "Επαναφορά έκδοσης") -> Prop | None:
        fields = {key: snapshot.get(key) for key in SNAPSHOT_FIELDS if key in snapshot}
        return self.update(prop_id, note=note, **fields)
