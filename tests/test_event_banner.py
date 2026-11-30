from fastapi.testclient import TestClient
import app
from championship.storage import Store


def test_optional_event_banner(tmp_path, monkeypatch):
    path = tmp_path / "event-banner.jpg"
    monkeypatch.setattr(app, "event_banner_path", lambda: path)
    store = Store(tmp_path / "test.sqlite3")
    participant = TestClient(app.create_app("participant", store))
    assert participant.get("/event-banner").status_code == 404
    assert 'id="event-banner"' in participant.get("/").text
    path.write_bytes(b"test image content")
    response = participant.get("/event-banner")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == path.read_bytes()
    admin = TestClient(app.create_app("admin", store))
    assert admin.get("/event-banner").status_code == 404
