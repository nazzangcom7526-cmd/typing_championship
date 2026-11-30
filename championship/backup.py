"""SQLite snapshots; GUI requires all servers stopped before restore."""
import sqlite3
import tempfile
import os
from contextlib import closing
from datetime import datetime
from pathlib import Path
from .storage import SCHEMA


def readonly(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=10)


def signature(conn):
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {n: tuple(conn.execute('PRAGMA table_info("' + n.replace('"', '""') + '")'))
            for n in names}


def validate(conn):
    conn.execute("PRAGMA trusted_schema=OFF")
    with closing(sqlite3.connect(":memory:")) as expected:
        expected.executescript(SCHEMA)
        if signature(conn) != signature(expected):
            raise ValueError("Incompatible championship database schema")
        expected_objects = set(expected.execute(
            "SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
        actual_objects = set(conn.execute(
            "SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
        if expected_objects != actual_objects:
            raise ValueError("Unexpected database objects")
    if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database integrity check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Database foreign key check failed")


def snapshot(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or destination.exists():
        raise ValueError("Choose a new backup filename, not an existing database")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(suffix=".sqlite3", dir=destination.parent)
    os.close(fd)
    try:
        with closing(readonly(source)) as src, closing(sqlite3.connect(temp)) as dst:
            src.backup(dst)
            validate(dst)
            dst.execute("PRAGMA journal_mode=DELETE")
        if destination.exists():
            raise FileExistsError(destination)
        os.replace(temp, destination)
        return destination
    finally:
        Path(temp).unlink(missing_ok=True)


def restore(source, live_db):
    source, live_db = Path(source).resolve(), Path(live_db).resolve()
    if source == live_db:
        raise ValueError("Select a separate backup file")
    live_db.parent.mkdir(parents=True, exist_ok=True)
    # Restore from a verified, isolated copy to prevent source changes mid-operation.
    with tempfile.TemporaryDirectory() as tmp:
        verified = snapshot(source, Path(tmp) / "verified.sqlite3")
        safety = None
        if live_db.exists():
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            safety = snapshot(live_db, live_db.parent / "backups" / f"before_restore_{stamp}.sqlite3")
        with closing(readonly(verified)) as src, closing(sqlite3.connect(live_db, timeout=10)) as dst:
            src.backup(dst)
            validate(dst)
        return safety
