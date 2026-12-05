"""Database engine and session management.

Every operation opens a short-lived session, which keeps the worker threads
(Job Queue) and the Qt main thread from sharing SQLAlchemy sessions.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.backups import BackupManager
from app.database.migrations import migrate
from app.logging_setup import get_logger

log = get_logger("database")


class Database:
    def __init__(self, db_path: Path | str, echo: bool = False):
        self.db_path = Path(db_path)
        if self.db_path != Path(":memory:"):
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{self.db_path.as_posix()}"
        self.engine: Engine = create_engine(
            url,
            echo=echo,
            future=True,
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        self._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False, autoflush=False
        )
        self._install_sqlite_pragmas()
        self.backups = BackupManager(self.db_path)
        try:
            self.migration = migrate(self.engine, self.db_path)
            if self.db_path != Path(":memory:"):
                self.backups.daily()
        except Exception:
            self.engine.dispose()
            raise
        log.info("Database ready at %s", self.db_path)

    def _install_sqlite_pragmas(self) -> None:
        @event.listens_for(self.engine, "connect")
        def _set_pragmas(dbapi_connection, _record):  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def execute(self, statement: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(statement))

    def dispose(self) -> None:
        self.engine.dispose()

    def integrity_check(self) -> str:
        with self.engine.connect() as conn:
            return str(conn.execute(text("PRAGMA integrity_check")).scalar())
