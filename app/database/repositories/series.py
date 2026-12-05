"""Series repository."""

from __future__ import annotations

from app.database.db import Database
from app.database.models import Character, Episode, Location, Prop, Series, utcnow


class SeriesRepository:
    def __init__(self, db: Database):
        self.db = db

    def list(self, search: str = "") -> list[Series]:
        with self.db.session() as session:
            query = session.query(Series)
            if search.strip():
                like = f"%{search.strip()}%"
                query = query.filter(Series.name.ilike(like))
            rows = query.order_by(Series.updated_at.desc()).all()
            for row in rows:
                session.expunge(row)
            return rows

    def get(self, series_id: str) -> Series | None:
        if not series_id:
            return None
        with self.db.session() as session:
            row = session.get(Series, series_id)
            if row is not None:
                session.expunge(row)
            return row

    def create(
        self,
        name: str,
        description: str = "",
        style_prompt: str = "",
        language: str = "el",
        humor_type: str = "",
        target_episode_seconds: int = 45,
        color_palette: str = "",
    ) -> Series:
        with self.db.session() as session:
            row = Series(
                name=name.strip() or "Νέα σειρά",
                description=description,
                style_prompt=style_prompt,
                language=language,
                humor_type=humor_type,
                target_episode_seconds=target_episode_seconds,
                color_palette=color_palette,
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def update(self, series_id: str, **fields) -> Series | None:
        allowed = {
            "name",
            "description",
            "style_prompt",
            "color_palette",
            "language",
            "humor_type",
            "target_episode_seconds",
            "cover_asset_id",
        }
        with self.db.session() as session:
            row = session.get(Series, series_id)
            if row is None:
                return None
            for key, value in fields.items():
                if key in allowed and value is not None:
                    setattr(row, key, value)
            row.updated_at = utcnow()
            session.flush()
            session.expunge(row)
            return row

    def delete(self, series_id: str) -> None:
        with self.db.session() as session:
            row = session.get(Series, series_id)
            if row is not None:
                session.delete(row)

    def stats(self, series_id: str) -> dict[str, int]:
        with self.db.session() as session:
            return {
                "characters": session.query(Character)
                .filter(Character.series_id == series_id)
                .count(),
                "locations": session.query(Location)
                .filter(Location.series_id == series_id)
                .count(),
                "props": session.query(Prop)
                .filter(Prop.series_id == series_id)
                .count(),
                "episodes": session.query(Episode)
                .filter(Episode.series_id == series_id)
                .count(),
            }

    def total_count(self) -> int:
        with self.db.session() as session:
            return session.query(Series).count()
