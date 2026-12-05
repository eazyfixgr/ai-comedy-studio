"""Episode repository (foundation for the AI Director milestone)."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import Episode


class EpisodeRepository:
    def __init__(self, db: Database):
        self.db = db

    def list_for_series(self, series_id: str) -> list[Episode]:
        with self.db.session() as session:
            rows = (
                session.query(Episode)
                .filter(Episode.series_id == series_id)
                .order_by(Episode.order_index.asc(), Episode.created_at.asc())
                .all()
            )
            for row in rows:
                session.expunge(row)
            return rows

    def get(self, episode_id: str) -> Episode | None:
        with self.db.session() as session:
            row = session.get(Episode, episode_id)
            if row is not None:
                session.expunge(row)
            return row

    def create(
        self, series_id: str, title: str, premise: str = "", language: str = "el"
    ) -> Episode:
        with self.db.session() as session:
            max_index = (
                session.query(Episode.order_index)
                .filter(Episode.series_id == series_id)
                .order_by(Episode.order_index.desc())
                .first()
            )
            next_index = (max_index[0] + 1) if max_index else 1
            row = Episode(
                series_id=series_id,
                title=title.strip() or "Νέο επεισόδιο",
                premise=premise,
                language=language,
                order_index=next_index,
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def update(self, episode_id: str, **fields) -> Episode | None:
        allowed = {"title", "premise", "language", "status", "order_index"}
        with self.db.session() as session:
            row = session.get(Episode, episode_id)
            if row is None:
                return None
            for key, value in fields.items():
                if key in allowed and value is not None:
                    setattr(row, key, value)
            session.flush()
            session.expunge(row)
            return row

    def delete(self, episode_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Episode, episode_id)
            if row is not None:
                session.delete(row)

    def recent(self, limit: int = 8) -> list[Episode]:
        with self.db.session() as session:
            rows = (
                session.query(Episode)
                .order_by(Episode.created_at.desc())
                .limit(limit)
                .all()
            )
            for row in rows:
                session.expunge(row)
            return rows
