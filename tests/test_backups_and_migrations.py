from contextlib import closing
import json
import sqlite3

import pytest

from app.database.backups import BackupManager, verify_database
from app.database.db import Database
from app.database.migrations import LATEST_VERSION, MigrationError
from app.database.repositories.assets import AssetRepository
from app.database.repositories.references import ReferenceRepository
from app.database.repositories.series import SeriesRepository


def test_online_snapshot_includes_wal_and_restores_without_overwriting(studio, series, tmp_path):
    # Keep the source open with committed data in WAL; a plain file copy is insufficient.
    with studio.db.engine.connect() as source:
        source.exec_driver_sql("PRAGMA wal_autocheckpoint=0")
        SeriesRepository(studio.db).create("Δεύτερη σειρά — ελληνικά")
        info = studio.db.backups.create()
        assert studio.db.backups.verify(info.path) == LATEST_VERSION
        with closing(sqlite3.connect(info.path)) as copy:
            assert copy.execute("SELECT COUNT(*) FROM series").fetchone()[0] == 2
    target = tmp_path / "αντίγραφο" / "studio.db"
    studio.db.backups.restore_to_new_file(info.path, target)
    assert verify_database(target) == LATEST_VERSION
    with pytest.raises(FileExistsError):
        studio.db.backups.restore_to_new_file(info.path, target)
    with pytest.raises(FileExistsError):
        studio.db.backups.restore_to_new_file(info.path, studio.db.db_path)


def legacy_database(path):
    db = Database(path)
    row = SeriesRepository(db).create("Παλιά σειρά")
    asset = AssetRepository(db).create("image", "library/legacy.png")
    ReferenceRepository(db).add("character", "legacy-character", asset.id, approved=True)
    with db.engine.begin() as conn:
        conn.exec_driver_sql('ALTER TABLE "references" DROP COLUMN review_status')
        conn.exec_driver_sql("DROP TABLE schema_migrations")
        conn.exec_driver_sql("PRAGMA user_version=0")
    db.dispose()
    return row.id


def test_legacy_migration_preserves_rows_and_has_verified_original_backup(tmp_path):
    path = tmp_path / "database" / "studio.db"
    series_id = legacy_database(path)
    db = Database(path)
    try:
        assert db.migration.previous_version == 0
        backup = db.migration.backup_path
        assert backup is not None
        assert db.backups.verify(backup) == 0
        with closing(sqlite3.connect(backup)) as conn:
            columns = [row[1] for row in conn.execute('PRAGMA table_info("references")')]
            assert "review_status" not in columns
        assert SeriesRepository(db).get(series_id).name == "Παλιά σειρά"
        views = ReferenceRepository(db).list("character", "legacy-character")
        assert views[0].review_status == "approved"
        with db.engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA user_version").scalar() == LATEST_VERSION
            assert conn.exec_driver_sql("SELECT COUNT(*) FROM schema_migrations").scalar() == 2
    finally:
        db.dispose()


def test_failed_migration_rolls_back_and_keeps_original(tmp_path, monkeypatch):
    from app.database.migrations import runner

    path = tmp_path / "database" / "studio.db"
    legacy_database(path)

    def fail(conn):
        runner._reference_review_status(conn)
        raise RuntimeError("δοκιμαστική αποτυχία migration")

    monkeypatch.setattr(runner, "STEPS", ((1, "baseline", runner._baseline), (2, "failure", fail)))
    with pytest.raises(MigrationError, match="Backup"):
        Database(path)
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM series").fetchone()[0] == 1
        columns = [row[1] for row in conn.execute('PRAGMA table_info("references")')]
        assert "review_status" not in columns
    assert list((tmp_path / "backups" / "database").glob("studio-before-migration-*.sqlite3"))


def test_future_schema_is_not_downgraded(tmp_path):
    path = tmp_path / "database" / "studio.db"
    db = Database(path)
    db.execute("PRAGMA user_version=99")
    db.dispose()
    with pytest.raises(MigrationError, match="99"):
        Database(path)
    assert verify_database(path) == 99


def test_backup_checksum_and_daily_rotation_are_verifiable(studio):
    manager = studio.db.backups
    assert manager.daily() is None
    info = manager.create()
    metadata = info.path.with_suffix(".json")
    data = json.loads(metadata.read_text(encoding="utf-8"))
    data["sha256"] = "wrong"
    metadata.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        manager.verify(info.path)
    assert isinstance(manager, BackupManager)
