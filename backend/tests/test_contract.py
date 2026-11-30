"""Frontend contract: error shape, upload types, audio formats, field keys per doc_type."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.routers.voice import audio_kind
from app.seed import demo_items

CONTRACT_KEYS = {
    "movie_ticket": ["movie", "theatre", "date", "time", "seats", "booking_id"],
    "pan_card": ["name", "pan", "dob"],
    "flight_ticket": ["flight", "route", "departure", "pnr"],
    "boarding_pass": ["flight", "seat", "gate", "boarding", "pnr"],
    "wifi": ["network", "username", "password"],
    "grocery_list": [],
    "whiteboard": [],
}
SENSITIVE = {("pan_card", "pan"), ("wifi", "password")}


@pytest.fixture
def client(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "mongodb_uri", "")  # these routes must not need the database
    monkeypatch.setattr(s, "rate_limit_enabled", False)
    from app.main import app

    return TestClient(app, raise_server_exceptions=False)  # no `with`: lifespan (DB) is not started


def assert_error(r, status, code):
    assert r.status_code == status
    body = r.json()
    assert body["error"] == code
    assert isinstance(body["message"], str) and body["message"]
    assert "detail" not in body


def test_error_shapes(client):
    c = client
    if True:
        assert_error(c.get("/api/does-not-exist"), 404, "not_found")
        assert_error(c.post("/api/query", json={}), 422, "invalid_request")
        r = c.post("/api/items/upload-url", json={"filename": "a.zip", "mime_type": "application/zip", "size_bytes": 9})
        assert_error(r, 415, "unsupported_type")
        assert r.json()["message"] == "That file type isn't supported yet."
        r = c.post("/api/items/upload-url", json={"filename": "a.pdf", "mime_type": "application/pdf",
                                                         "size_bytes": 6_000_000})
        assert_error(r, 413, "file_too_large")
        assert r.json()["max_bytes"] == 5 * 1024 * 1024
        assert_error(c.delete("/api/health"), 405, "method_not_allowed")


@pytest.mark.parametrize("mime,ok", [
    ("image/jpeg", True), ("image/png", True), ("image/webp", True), ("application/pdf", True), ("image/jpg", True),
    ("image/heic", False), ("image/gif", False), ("text/plain", False), ("application/zip", False),
])
def test_upload_types(client, mime, ok):
    r = client.post("/api/items/upload-url", json={"filename": "f", "mime_type": mime, "size_bytes": 10})
    assert (r.status_code == 200) == ok, r.text


def test_audio_kind_ignores_filename():
    assert audio_kind("audio/webm;codecs=opus", b"") == ("query.webm", "audio/webm")
    assert audio_kind("audio/mp4", b"") == ("query.m4a", "audio/mp4")
    assert audio_kind("application/octet-stream", b"\x00\x00\x00\x20ftypM4A ")[0] == "query.m4a"
    assert audio_kind("", b"\x1aE\xdf\xa3....")[0] == "query.webm"


def test_seed_field_keys_match_contract():
    now = datetime(2026, 11, 30, 10, tzinfo=ZoneInfo("Asia/Kolkata"))
    seen = set()
    for spec in demo_items(now):
        dt = spec["ex"]["doc_type"]
        if dt not in CONTRACT_KEYS:
            continue
        seen.add(dt)
        fields = spec["ex"].get("fields", [])
        assert [f[0] for f in fields] == CONTRACT_KEYS[dt], dt
        for f in fields:
            assert (len(f) > 3 and f[3]) == ((dt, f[0]) in SENSITIVE), (dt, f[0])
    assert seen == set(CONTRACT_KEYS)
