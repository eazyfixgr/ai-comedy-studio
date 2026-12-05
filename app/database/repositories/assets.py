"""Asset metadata repository."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import Asset
from app.database.models import GenerationHistory, Reference
from sqlalchemy import and_, or_, select


class AssetRepository:
    def __init__(self, db: Database):
        self.db = db

    def create(
        self,
        asset_type: str,
        relative_path: str,
        mime_type: str = "application/octet-stream",
        sha256: str = "",
        file_size: int = 0,
        width: int = 0,
        height: int = 0,
        title: str = "",
        prompt: str = "",
        provider: str = "",
        model: str = "",
        meta: dict | None = None,
    ) -> Asset:
        with self.db.session() as session:
            row = Asset(
                asset_type=asset_type,
                relative_path=relative_path,
                mime_type=mime_type,
                sha256=sha256,
                file_size=file_size,
                width=width,
                height=height,
                title=title,
                prompt=prompt,
                provider=provider,
                model=model,
                meta_json=meta or {},
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def get(self, asset_id: str) -> Asset | None:
        if not asset_id:
            return None
        with self.db.session() as session:
            row = session.get(Asset, asset_id)
            if row is not None:
                session.expunge(row)
            return row

    def get_many(self, asset_ids: list[str]) -> dict[str, Asset]:
        ids = [asset_id for asset_id in asset_ids if asset_id]
        if not ids:
            return {}
        with self.db.session() as session:
            rows = session.query(Asset).filter(Asset.id.in_(ids)).all()
            result: dict[str, Asset] = {}
            for row in rows:
                session.expunge(row)
                result[row.id] = row
            return result

    def find_by_sha256(
        self, sha256: str, asset_type: str | None = None
    ) -> Asset | None:
        if not sha256:
            return None
        with self.db.session() as session:
            query = session.query(Asset).filter(Asset.sha256 == sha256)
            if asset_type:
                query = query.filter(Asset.asset_type == asset_type)
            row = query.order_by(Asset.created_at.asc()).first()
            if row is not None:
                session.expunge(row)
            return row

    def update_meta(self, asset_id: str, updates: dict) -> Asset | None:
        with self.db.session() as session:
            row = session.get(Asset, asset_id)
            if row is None:
                return None
            merged = dict(row.meta_json or {})
            merged.update(updates)
            row.meta_json = merged
            session.flush()
            session.expunge(row)
            return row

    def delete(self, asset_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Asset, asset_id)
            if row is not None:
                session.delete(row)

    def recent(self, limit: int = 20) -> list[Asset]:
        with self.db.session() as session:
            rows = (
                session.query(Asset)
                .order_by(Asset.created_at.desc())
                .limit(limit)
                .all()
            )
            for row in rows:
                session.expunge(row)
            return rows

    def count_by_type(self, asset_type: str) -> int:
        with self.db.session() as session:
            return session.query(Asset).filter(Asset.asset_type == asset_type).count()

    @staticmethod
    def _owner_condition(entity_type: str, entity_id: str):
        history = select(GenerationHistory.asset_id).where(
            GenerationHistory.entity_type == entity_type, GenerationHistory.entity_id == entity_id,
        )
        references = select(Reference.asset_id).where(
            Reference.entity_type == entity_type, Reference.entity_id == entity_id,
        )
        return or_(Asset.id.in_(history), Asset.id.in_(references), and_(
            Asset.meta_json["entity_type"].as_string() == entity_type,
            Asset.meta_json["entity_id"].as_string() == entity_id,
        ))

    def for_entity(self, entity_type: str, entity_id: str, limit: int = 250) -> list[Asset]:
        with self.db.session() as session:
            rows = session.query(Asset).filter(
                Asset.asset_type == "image", self._owner_condition(entity_type, entity_id),
            ).order_by(Asset.created_at.desc(), Asset.id.desc()).limit(limit).all()
            for row in rows:
                session.expunge(row)
            return rows

    def belongs_to(self, asset_id: str, entity_type: str, entity_id: str) -> bool:
        with self.db.session() as session:
            return session.query(Asset.id).filter(
                Asset.id == asset_id, Asset.asset_type == "image",
                self._owner_condition(entity_type, entity_id),
            ).first() is not None
