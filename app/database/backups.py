"""Consistent SQLite snapshots, including committed WAL data, verified before use."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class BackupInfo:
    path: Path
    sha256: str
    size: int
    schema_version: int
    created_at: str
    reason: str


def verify_database(path: Path) -> int:
    if not path.is_file():
        raise FileNotFoundError(f"Δεν βρέθηκε το αρχείο βάσης: {path}")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        rows = [row[0] for row in conn.execute("PRAGMA integrity_check")]
        if rows != ["ok"]:
            raise ValueError(f"Αποτυχία ελέγχου ακεραιότητας: {rows}")
        return int(conn.execute("PRAGMA user_version").fetchone()[0])


def database_copy(source: Path, destination: Path) -> None:
    """SQLite backup API, never a plain copy of a potentially WAL-backed file."""
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst, pages=256, sleep=0.01)
            dst.execute("PRAGMA journal_mode=DELETE")


class BackupManager:
    def __init__(self, database_path: Path, directory: Path | None = None):
        self.database_path = Path(database_path)
        self.directory = directory or self.database_path.parent.parent / "backups" / "database"

    def create(self, reason: str = "manual") -> BackupInfo:
        if not re.fullmatch(r"[a-z-]+", reason):
            raise ValueError("Invalid backup reason")
        verify_database(self.database_path)
        self.directory.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc)
        target = self.directory / f"studio-{reason}-{now:%Y%m%d-%H%M%S-%f}.sqlite3"
        temp = target.with_suffix(".tmp")
        try:
            database_copy(self.database_path, temp)
            version = verify_database(temp)
            digest = hashlib.sha256(temp.read_bytes()).hexdigest()
            info = BackupInfo(target, digest, temp.stat().st_size, version, now.isoformat(), reason)
            os.replace(temp, target)
            metadata = {**asdict(info), "path": target.name}
            target.with_suffix(".json").write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            return info
        finally:
            temp.unlink(missing_ok=True)

    def latest(self) -> Path | None:
        if not self.directory.exists():
            return None
        files = sorted(self.directory.glob("studio-*.sqlite3"), key=lambda p: p.stat().st_mtime)
        return files[-1] if files else None

    def verify(self, path: Path) -> int:
        version = verify_database(path)
        manifest = path.with_suffix(".json")
        if manifest.is_file():
            data = json.loads(manifest.read_text(encoding="utf-8"))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if data.get("sha256") != digest:
                raise ValueError("Το backup δεν συμφωνεί με το αποθηκευμένο SHA-256.")
        return version

    def daily(self) -> BackupInfo | None:
        date = datetime.now(timezone.utc).strftime("%Y%m%d")
        existing = list(self.directory.glob(f"studio-daily-{date}-*.sqlite3"))
        if existing:
            self.verify(existing[-1])
            return None
        info = self.create("daily")
        # Rotate only our automatic daily files; manual/migration backups are retained.
        files = sorted(self.directory.glob("studio-daily-*.sqlite3"))
        for old in files[:-20]:
            old.unlink()
            old.with_suffix(".json").unlink(missing_ok=True)
        return info

    def restore_to_new_file(self, backup: Path, destination: Path) -> Path:
        """Offline restore to a NEW database; never replace the running project."""
        from app.database.migrations import LATEST_VERSION

        version = self.verify(backup)
        if version > LATEST_VERSION:
            raise ValueError("Το backup χρειάζεται νεότερη έκδοση της εφαρμογής.")
        if destination.exists():
            raise FileExistsError("Η επαναφορά απαιτεί νέο αρχείο βάσης.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp = destination.with_name(destination.name + ".restoring")
        if temp.exists():
            raise FileExistsError("Υπάρχει ήδη αρχείο επαναφοράς σε εξέλιξη.")
        created_destination = False
        try:
            database_copy(backup, temp)
            verify_database(temp)
            # Exclusive creation protects a destination created after the initial check.
            with destination.open("xb") as handle:
                created_destination = True
                handle.write(temp.read_bytes())
                handle.flush()
                os.fsync(handle.fileno())
            verify_database(destination)
            return destination
        except Exception:
            if created_destination:
                destination.unlink(missing_ok=True)
            raise
        finally:
            temp.unlink(missing_ok=True)
