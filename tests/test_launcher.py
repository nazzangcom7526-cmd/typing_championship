import socket
import time
import urllib.request
import json
from pathlib import Path
import pytest

from app import create_app
from championship.storage import Store
from championship.backup import snapshot, restore
from championship.runtime import Runtime


def wait_for(predicate, timeout=25):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.05)
    raise AssertionError("Timed out")


def test_snapshot_restore_preserves_records(tmp_path):
    db = tmp_path / "championship.sqlite3"
    s = Store(db)
    uid = s.register("testuser", "Synthetic", "example-password")
    s.publish("Demo", ["one", "two", "three"])
    saved = snapshot(db, tmp_path / "backup.sqlite3")
    s.register("seconduser", "Synthetic 2", "example-password")
    safety = restore(saved, db)
    assert safety.is_file()
    assert Store(db).authenticate("testuser", "example-password") == uid
    assert Store(db).authenticate("seconduser", "example-password") is None
    assert Store(safety).authenticate("seconduser", "example-password") is not None
    with Store(db).connect() as conn:
        assert conn.execute("SELECT count(*) FROM contests").fetchone()[0] == 1


def test_invalid_restore_leaves_live_db_unchanged(tmp_path):
    db = tmp_path / "live.sqlite3"
    s = Store(db)
    s.publish("Demo", ["test"])
    bad = tmp_path / "bad.sqlite3"
    bad.write_bytes(b"not a database")
    with pytest.raises(Exception):
        restore(bad, db)
    with s.connect() as c:
        assert c.execute("SELECT count(*) FROM contests").fetchone()[0] == 1
    with pytest.raises(ValueError):
        restore(db, db)


def test_runtime_real_http_restart(tmp_path):
    runtime = Runtime(create_app, tmp_path)
    try:
        runtime.start(0, 0)
        wait_for(lambda: runtime.state in ("running", "error"))
        assert runtime.state == "running", runtime.error
        old_key = runtime.admin_code
        for url, role in ((runtime.urls[0], "participant"), (runtime.admin_url, "admin")):
            with urllib.request.urlopen(url + "/health", timeout=5) as response:
                assert json.load(response) == {"role": role, "status": "ok"}
        runtime.stop()
        wait_for(runtime.idle)
        assert runtime.state == "stopped"
        runtime.start(0, 0)
        wait_for(lambda: runtime.state in ("running", "error"))
        assert runtime.state == "running", runtime.error
        assert runtime.admin_code != old_key
    finally:
        runtime.stop()
        wait_for(runtime.idle)


def test_runtime_port_conflict(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        runtime = Runtime(create_app, tmp_path)
        runtime.start(sock.getsockname()[1], 0)
        wait_for(runtime.idle)
        assert runtime.state == "error"
        assert runtime.admin_code == ""
