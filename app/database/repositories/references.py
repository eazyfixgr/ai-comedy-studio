"""Reference (approved image) repository."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.database.db import Database
from app.database.models import Asset, Reference, Character, Location, Prop
from sqlalchemy import and_, or_, select


@dataclass
class ReferenceView:
    id: str
    entity_type: str
    entity_id: str
    asset_id: str
    role: str
    approved: bool
    review_status: str
    notes: str
    created_at: datetime
    relative_path: str
    mime_type: str
    provider: str
    model: str
    prompt: str
    width: int
    height: int
    asset_type: str


def _view(reference: Reference, asset: Asset) -> ReferenceView:
    return ReferenceView(
        id=reference.id,
        entity_type=reference.entity_type,
        entity_id=reference.entity_id,
        asset_id=reference.asset_id,
        role=reference.role,
        approved=reference.approved,
        review_status=reference.review_status,
        notes=reference.notes,
        created_at=reference.created_at,
        relative_path=asset.relative_path,
        mime_type=asset.mime_type,
        provider=asset.provider,
        model=asset.model,
        prompt=asset.prompt,
        width=asset.width,
        height=asset.height,
        asset_type=asset.asset_type,
    )


class ReferenceRepository:
    def __init__(self, db: Database):
        self.db = db

    def add(
        self,
        entity_type: str,
        entity_id: str,
        asset_id: str,
        role: str = "master",
        approved: bool = False,
        notes: str = "",
        review_status: str = "needs_review",
    ) -> Reference:
        with self.db.session() as session:
            row = Reference(
                entity_type=entity_type,
                entity_id=entity_id,
                asset_id=asset_id,
                role=role,
                approved=approved,
                review_status="approved" if approved else review_status,
                notes=notes,
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def list(
        self,
        entity_type: str,
        entity_id: str,
        approved: bool | None = None,
        role: str | None = None,
        review_status: str | None = None,
    ) -> list[ReferenceView]:
        with self.db.session() as session:
            query = (
                session.query(Reference, Asset)
                .join(Asset, Reference.asset_id == Asset.id)
                .filter(
                    Reference.entity_type == entity_type,
                    Reference.entity_id == entity_id,
                )
            )
            if approved is not None:
                query = query.filter(Reference.approved == approved)
            if role is not None:
                query = query.filter(Reference.role == role)
            if review_status is not None:
                query = query.filter(Reference.review_status == review_status)
            query = query.order_by(
                Reference.approved.desc(), Reference.created_at.desc()
            )
            return [_view(reference, asset) for reference, asset in query.all()]

    def get(self, reference_id: str) -> Reference | None:
        with self.db.session() as session:
            row = session.get(Reference, reference_id)
            if row is not None:
                session.expunge(row)
            return row

    def for_series(self, series_id: str | None) -> list[ReferenceView]:
        conditions = []
        for entity_type, model in (("character", Character), ("location", Location), ("prop", Prop)):
            series = model.series_id.is_(None)
            if series_id is not None:
                series = or_(series, model.series_id == series_id)
            conditions.append(and_(Reference.entity_type == entity_type,
                                   Reference.entity_id.in_(select(model.id).where(series))))
        with self.db.session() as session:
            rows = session.query(Reference, Asset).join(Asset, Reference.asset_id == Asset.id).filter(
                Reference.approved.is_(True), Reference.role != "master_archived",
                Asset.asset_type == "image", or_(*conditions),
            ).order_by(Reference.created_at.desc()).all()
            return [_view(reference, asset) for reference, asset in rows]

    def find_master(self, entity_type: str, entity_id: str) -> ReferenceView | None:
        rows = self.list(entity_type, entity_id, approved=True, role="master")
        return rows[0] if rows else None

    def find_by_asset(
        self, entity_type: str, entity_id: str, asset_id: str
    ) -> Reference | None:
        with self.db.session() as session:
            row = (
                session.query(Reference)
                .filter(
                    Reference.entity_type == entity_type,
                    Reference.entity_id == entity_id,
                    Reference.asset_id == asset_id,
                )
                .order_by(Reference.created_at.desc())
                .first()
            )
            if row is not None:
                session.expunge(row)
            return row

    def update(
        self,
        reference_id: str,
        approved: bool | None = None,
        role: str | None = None,
        notes: str | None = None,
        review_status: str | None = None,
    ) -> Reference | None:
        with self.db.session() as session:
            row = session.get(Reference, reference_id)
            if row is None:
                return None
            if approved is not None:
                row.approved = approved
                row.review_status = "approved" if approved else "needs_review"
            if review_status is not None:
                row.review_status = review_status
            if role is not None:
                row.role = role
            if notes is not None:
                row.notes = notes
            session.flush()
            session.expunge(row)
            return row

    def archive_other_masters(self, entity_type: str, entity_id: str) -> None:
        with self.db.session() as session:
            rows = (
                session.query(Reference)
                .filter(
                    Reference.entity_type == entity_type,
                    Reference.entity_id == entity_id,
                    Reference.role == "master",
                    Reference.approved.is_(True),
                )
                .all()
            )
            for row in rows:
                row.role = "master_archived"

    def approve_as_master(self, reference_id: str) -> Reference | None:
        # Archiving the old master and approving the new one must commit together.
        with self.db.session() as session:
            reference = session.get(Reference, reference_id)
            if reference is None:
                return None
            others = session.query(Reference).filter(
                Reference.entity_type == reference.entity_type,
                Reference.entity_id == reference.entity_id,
                Reference.id != reference_id, Reference.role == "master",
                Reference.approved.is_(True),
            ).all()
            for previous in others:
                previous.role = "master_archived"
            reference.approved = True
            reference.review_status = "approved"
            reference.role = "master"
            session.flush()
            session.expunge(reference)
            return reference

    def reject(self, reference_id: str) -> Reference | None:
        return self.update(reference_id, approved=False, review_status="rejected")

    def restore_as_pending(self, reference_id: str) -> Reference | None:
        return self.update(reference_id, approved=False, review_status="needs_review")

    def delete(self, reference_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Reference, reference_id)
            if row is not None:
                session.delete(row)

    def delete_for_entity(self, entity_type: str, entity_id: str) -> None:
        with self.db.session() as session:
            session.query(Reference).filter(
                Reference.entity_type == entity_type,
                Reference.entity_id == entity_id,
            ).delete(synchronize_session=False)
