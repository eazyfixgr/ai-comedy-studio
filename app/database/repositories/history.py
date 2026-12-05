"""Generation history repository (prompts, providers, costs, reuse hashes)."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import GenerationHistory
from app.core.redaction import redact, sanitize_data


class HistoryRepository:
    def __init__(self, db: Database):
        self.db = db

    def record(
        self,
        *,
        provider: str,
        model: str,
        kind: str,
        prompt: str,
        asset_id: str | None = None,
        job_id: str | None = None,
        entity_type: str = "",
        entity_id: str = "",
        options: dict | None = None,
        reference_asset_ids: list[str] | None = None,
        content_hash: str = "",
        cost_usd: float = 0.0,
        success: bool = True,
        error: str = "",
    ) -> GenerationHistory:
        with self.db.session() as session:
            row = GenerationHistory(
                provider=provider,
                model=model,
                kind=kind,
                prompt=redact(prompt),
                asset_id=asset_id,
                job_id=job_id,
                entity_type=entity_type,
                entity_id=entity_id,
                options_json=sanitize_data(options or {}),
                reference_asset_ids=list(reference_asset_ids or []),
                content_hash=content_hash,
                cost_usd=float(cost_usd or 0.0),
                success=success,
                error=redact(error),
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def reusable_asset(
        self, content_hash: str, entity_type: str, entity_id: str
    ) -> str | None:
        if not content_hash:
            return None
        with self.db.session() as session:
            row = (
                session.query(GenerationHistory)
                .filter(
                    GenerationHistory.content_hash == content_hash,
                    GenerationHistory.entity_type == entity_type,
                    GenerationHistory.entity_id == entity_id,
                    GenerationHistory.success.is_(True),
                    GenerationHistory.asset_id.isnot(None),
                )
                .order_by(GenerationHistory.created_at.desc())
                .first()
            )
            return row.asset_id if row else None

    def list_recent(self, limit: int = 50) -> list[GenerationHistory]:
        with self.db.session() as session:
            rows = (
                session.query(GenerationHistory)
                .order_by(GenerationHistory.created_at.desc())
                .limit(limit)
                .all()
            )
            for row in rows:
                session.expunge(row)
            return rows

    def count_for_job(self, job_id: str) -> int:
        with self.db.session() as session:
            return (
                session.query(GenerationHistory)
                .filter(GenerationHistory.job_id == job_id)
                .count()
            )

    def for_asset(self, asset_id: str) -> GenerationHistory | None:
        with self.db.session() as session:
            row = session.query(GenerationHistory).filter(
                GenerationHistory.asset_id == asset_id,
            ).order_by(GenerationHistory.created_at.desc()).first()
            if row is not None:
                session.expunge(row)
            return row
