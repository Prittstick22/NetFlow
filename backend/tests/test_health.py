from fastapi.testclient import TestClient
from app.main import app

def test_health(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
