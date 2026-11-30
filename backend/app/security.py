"""Interim protection until per-user sign-in exists:
- admin key for /api/dev/* (seed, jobs, status)
- per-IP rate limits so nobody can burn AI credits or fill storage
"""

import hmac
import logging
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request

from app.config import get_settings
from app.db import get_db

log = logging.getLogger(__name__)

# bucket → (per minute, per day) requests per IP
LIMITS: dict[str, tuple[int, int]] = {
    "voice": (30, 300),    # Sarvam credits
    "upload": (20, 200),   # storage + Gemini extraction
    "query": (60, 1500),   # Atlas embedding quota (+ Gemini fallback)
    "write": (60, 1000),   # deletes, feedback, settings, sessions
    "read": (240, 10000),  # lists, items, files
}


def require_admin(request: Request) -> None:
    s = get_settings()
    if not s.admin_key:
        if s.vercel == "1":
            raise HTTPException(403, {"error": "admin_disabled", "message": "Set ADMIN_KEY to use /api/dev endpoints."})
        return  # local development without a key
    given = request.headers.get("x-admin-key", "")
    if not hmac.compare_digest(given, s.admin_key):
        raise HTTPException(401, {"error": "admin_key_required", "message": "Missing or wrong X-Admin-Key header."})


def client_ip(request: Request) -> str:
    # Vercel sets x-real-ip / x-forwarded-for to the real client address.
    ip = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return ip or (request.client.host if request.client else "unknown")


async def _hit(bucket: str, ip: str, period: str, seconds: int, limit: int) -> int | None:
    """Count one request; return seconds to wait if over the limit."""
    now = time.time()
    window = int(now // seconds)
    key = f"{bucket}:{period}:{ip}:{window}"
    expires = datetime.fromtimestamp((window + 1) * seconds, tz=timezone.utc) + timedelta(minutes=5)
    doc = await get_db().rate_limits.find_one_and_update(
        {"_id": key}, {"$inc": {"n": 1}, "$setOnInsert": {"expires_at": expires}},
        upsert=True, return_document=True,
    )
    if doc["n"] > limit:
        return int((window + 1) * seconds - now) + 1
    return None


def rate_limit(bucket: str):
    per_min, per_day = LIMITS[bucket]

    async def dependency(request: Request) -> None:
        s = get_settings()
        if not s.rate_limit_enabled or not s.mongodb_uri:
            return
        if s.admin_key and hmac.compare_digest(request.headers.get("x-admin-key", ""), s.admin_key):
            return  # admins (e.g. test scripts) are not limited
        ip = client_ip(request)
        try:
            wait = await _hit(bucket, ip, "m", 60, per_min) or await _hit(bucket, ip, "d", 86400, per_day)
        except Exception:
            log.exception("Rate limiter unavailable; allowing request")
            return
        if wait:
            raise HTTPException(
                429, {"error": "rate_limited", "message": "Too many requests. Please wait a moment and try again.",
                      "retry_after": wait},
                headers={"Retry-After": str(wait)},
            )

    return dependency
