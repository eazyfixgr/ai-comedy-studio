"""Location repository with version snapshots."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import Location, ProjectVersion, Reference, utcnow
from app.database.repositories.versions import VersionRepository, snapshot_from

SNAPSHOT_FIELDS = (
    "name",
    "series_id",
    "description",
    "location_type",
    "style_rules",
    "locked_attributes",
    "forbidden_changes",
    "status",
)


class LocationRepository:
    def __init__(self, db: Database):
        self.db = db
        self.versions = VersionRepository(db)

    def list(self, series_id: str | None = None, search: str = "") -> list[Location]:
        with self.db.session() as session:
            query = session.query(Location)
            if series_id:
                query = query.filter(Location.series_id == series_id)
            if search.strip():
                like = f"%{search.strip()}%"
                query = query.filter(
                    Location.name.ilike(like) | Location.description.ilike(like)
                )
            rows = query.order_by(Location.updated_at.desc()).all()
            for row in rows:
                session.expunge(row)
            return rows

    def get(self, location_id: str) -> Location | None:
        with self.db.session() as session:
            row = session.get(Location, location_id)
            if row is not None:
                session.expunge(row)
            return row

    def create(
        self,
        name: str,
        series_id: str | None = None,
        description: str = "",
        location_type: str = "house",
        style_rules: str = "",
        locked_attributes: list | None = None,
        forbidden_changes: list | None = None,
    ) -> Location:
        with self.db.session() as session:
            row = Location(
                name=name.strip() or "Νέα τοποθεσία",
                series_id=series_id or None,
                description=description,
                location_type=location_type,
                style_rules=style_rules,
                locked_attributes=list(locked_attributes or []),
                forbidden_changes=list(forbidden_changes or []),
            )
            session.add(row)
            session.flush()
            session.expunge(row)
        self.versions.record(
            "location", row.id, row.version, snapshot_from(row, SNAPSHOT_FIELDS),
            note="Δημιουργία τοποθεσίας",
        )
        return row

    def update(self, location_id: str, note: str = "", **fields) -> Location | None:
        allowed = set(SNAPSHOT_FIELDS)
        with self.db.session() as session:
            row = session.get(Location, location_id)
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
            "location", row.id, row.version, snapshot_from(row, SNAPSHOT_FIELDS), note=note
        )
        return row

    def set_status(self, location_id: str, status: str, note: str = "") -> Location | None:
        return self.update(location_id, note=note or f"Κατάσταση: {status}", status=status)

    def delete(self, location_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Location, location_id)
            if row is None:
                return
            session.query(Reference).filter(
                Reference.entity_type == "location",
                Reference.entity_id == location_id,
            ).delete(synchronize_session=False)
            session.query(ProjectVersion).filter(
                ProjectVersion.entity_type == "location",
                ProjectVersion.entity_id == location_id,
            ).delete(synchronize_session=False)
            session.delete(row)

    def restore(self, location_id: str, snapshot: dict, note: str = "Επαναφορά έκδοσης") -> Location | None:
        fields = {key: snapshot.get(key) for key in SNAPSHOT_FIELDS if key in snapshot}
        return self.update(location_id, note=note, **fields)
