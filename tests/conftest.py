import os

import pytest

os.environ["UPTIME_SKIP_AUTOAPP"] = "1"

from app import db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Әр тестке таза ДҚ: CI-де PostgreSQL (TEST_DATABASE_URL), жергілікті — SQLite."""
    pg_url = os.getenv("TEST_DATABASE_URL")
    if pg_url:
        monkeypatch.setenv("DATABASE_URL", pg_url)
        db.init_db(retries=5)
        db.query("TRUNCATE checks, targets RESTART IDENTITY CASCADE", fetch=None)
    else:
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture()
def fake_check(monkeypatch):
    """Желіге шықпау үшін check_url-ды ауыстырады."""
    results = []

    def _fake(url, timeout=5.0):
        return results.pop(0) if results else {
            "status_code": 200, "latency_ms": 12.5, "is_up": True, "error": None}

    monkeypatch.setattr("app.main.check_url", _fake)
    return results
