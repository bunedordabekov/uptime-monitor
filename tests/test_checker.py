"""Checker логикасының unit-тесттері (желіге шықпайды)."""
import requests

from app import checker
from app.main import uptime_percent, validate_target


class FakeResponse:
    def __init__(self, code):
        self.status_code = code


def test_check_url_up(monkeypatch):
    monkeypatch.setattr(checker.requests, "get", lambda *a, **k: FakeResponse(200))
    result = checker.check_url("https://example.com")
    assert result["is_up"] is True
    assert result["status_code"] == 200
    assert result["latency_ms"] >= 0


def test_check_url_server_error_is_down(monkeypatch):
    monkeypatch.setattr(checker.requests, "get", lambda *a, **k: FakeResponse(503))
    result = checker.check_url("https://example.com")
    assert result["is_up"] is False
    assert result["status_code"] == 503


def test_check_url_connection_error(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("no route")
    monkeypatch.setattr(checker.requests, "get", boom)
    result = checker.check_url("http://nonexistent.invalid")
    assert result == {"status_code": None, "latency_ms": None,
                      "is_up": False, "error": "ConnectionError"}


def test_uptime_percent():
    assert uptime_percent([]) is None
    assert uptime_percent([{"is_up": True}, {"is_up": False}]) == 50.0


def test_validate_target():
    assert validate_target({"name": "x", "url": "https://x.kz"}) is None
    assert validate_target({"name": "x", "url": "x.kz"}) is not None
    assert validate_target(None) is not None
