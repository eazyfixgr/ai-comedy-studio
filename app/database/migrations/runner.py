"""Upgrade both legacy unversioned projects and newly created studios atomically."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Connection, Engine

from app.database.backups import BackupManager
from app.database.models import Base

LATEST_VERSION = 2


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class MigrationResult:
    previous_version: int
    current_version: int
    backup_path: Path | None = None


def _baseline(conn: Connection) -> None:
    Base.metadata.create_all(conn)
    conn.exec_driver_sql(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
    )


def _reference_review_status(conn: Connection) -> None:
    conn.exec_driver_sql(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
    )
    columns = {item["name"] for item in inspect(conn).get_columns("references")}
    if "review_status" not in columns:
        conn.exec_driver_sql(
            'ALTER TABLE "references" ADD COLUMN review_status '
            "VARCHAR(30) NOT NULL DEFAULT 'needs_review'"
        )
        conn.exec_driver_sql(
            'UPDATE "references" SET review_status = \'approved\' WHERE approved = 1'
        )


STEPS = ((1, "baseline", _baseline), (2, "reference-review-state", _reference_review_status))


def _validate_schema(conn: Connection) -> None:
    inspector = inspect(conn)
    tables = set(inspector.get_table_names())
    for name, table in Base.metadata.tables.items():
        if name not in tables:
            raise MigrationError(f"Λείπει ο πίνακας {name} από τη βάση.")
        actual = {column["name"] for column in inspector.get_columns(name)}
        missing = set(table.columns.keys()) - actual
        if missing:
            raise MigrationError(f"Ασύμβατος πίνακας {name}: λείπουν {sorted(missing)}")


def migrate(engine: Engine, path: Path) -> MigrationResult:
    with engine.connect() as conn:
        version = int(conn.exec_driver_sql("PRAGMA user_version").scalar())
        existing = set(inspect(conn).get_table_names())
    if version > LATEST_VERSION:
        raise MigrationError(
            f"Η βάση είναι έκδοσης {version}, η εφαρμογή υποστηρίζει μέχρι {LATEST_VERSION}."
        )
    if existing and "series" not in existing:
        raise MigrationError("Το αρχείο δεν αναγνωρίζεται ως βάση AI Comedy Studio.")
    backup = None
    if existing and version < LATEST_VERSION and path != Path(":memory:"):
        backup = BackupManager(path).create("before-migration").path
    try:
        with engine.connect() as conn:
            # SQLite legacy transaction mode does not start a transaction for DDL.
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                for number, name, operation in STEPS:
                    if version < number:
                        operation(conn)
                        conn.exec_driver_sql(
                            "INSERT INTO schema_migrations VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))",
                            (number, name),
                        )
                        conn.exec_driver_sql(f"PRAGMA user_version = {number}")
                _validate_schema(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
    except Exception as exc:
        raise MigrationError(
            f"Η αναβάθμιση βάσης απέτυχε. Προηγούμενη έκδοση: {version}. "
            f"Backup: {backup or 'νέα βάση'}. {exc}"
        ) from exc
    return MigrationResult(version, LATEST_VERSION, backup)
