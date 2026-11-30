import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app import security
from app.config import get_settings


def _req(headers: dict) -> Request:
    return Request({"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                    "client": ("127.0.0.1", 1)})


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "admin_key", "")
    monkeypatch.setattr(s, "vercel", "")
    return s


def test_admin_key_checked(settings):
    settings.admin_key = "k1"
    security.require_admin(_req({"X-Admin-Key": "k1"}))
    for bad in ({}, {"X-Admin-Key": "nope"}):
        with pytest.raises(HTTPException) as e:
            security.require_admin(_req(bad))
        assert e.value.status_code == 401


def test_no_key_open_locally_closed_on_vercel(settings):
    security.require_admin(_req({}))
    settings.vercel = "1"
    with pytest.raises(HTTPException) as e:
        security.require_admin(_req({}))
    assert e.value.status_code == 403


def test_client_ip_prefers_platform_headers():
    assert security.client_ip(_req({"x-real-ip": "1.2.3.4"})) == "1.2.3.4"
    assert security.client_ip(_req({"x-forwarded-for": "5.6.7.8, 10.0.0.1"})) == "5.6.7.8"
    assert security.client_ip(_req({})) == "127.0.0.1"
