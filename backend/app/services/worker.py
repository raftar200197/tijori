"""Background worker: claims jobs and turns raw items into searchable records.

Runs as an asyncio task inside the API process (one free host for both).
Pipeline: extract → enrich (Gemini) → link supersedes → write chunks → ready.
"""

import asyncio
import io
import logging
import re
from datetime import datetime, timedelta

import httpx
from pymongo import ReturnDocument

from app.ai import gemini
from app.config import get_settings
from app.db import get_db
from app.services.items import apply_extraction, chunk_texts, link_supersedes, new_id, utcnow
from app.storage import get_storage

log = logging.getLogger(__name__)
_wake = asyncio.Event()


async def enqueue(db, item_id: str) -> None:
    await db.jobs.insert_one({"_id": new_id("job"), "item_id": item_id, "state": "pending", "attempts": 0,
                              "error": None, "locked_at": None, "created_at": utcnow()})
    _wake.set()


async def run_pending(db, limit: int = 5) -> int:
    """Process up to `limit` queued jobs now (serverless: a manual or cron trigger)."""
    n = 0
    while n < limit and await run_one(db):
        n += 1
    return n


async def claim_job(db) -> dict | None:
    stale = utcnow() - timedelta(minutes=5)
    return await db.jobs.find_one_and_update(
        {"$or": [{"state": "pending"}, {"state": "running", "locked_at": {"$lt": stale}}]},
        {"$set": {"state": "running", "locked_at": utcnow()}, "$inc": {"attempts": 1}},
        sort=[("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


def make_thumbnail(data: bytes) -> bytes | None:
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(data))
        im = im.convert("RGB")
        im.thumbnail((480, 480))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=80)
        return out.getvalue()
    except Exception:
        return None


def pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages[:20]).strip()
    except Exception:
        return ""


REDIRECT_WRAPPERS = {
    "www.linkedin.com": ("/safety/go", "url", "LinkedIn"),
    "linkedin.com": ("/safety/go", "url", "LinkedIn"),
    "l.facebook.com": ("/l.php", "u", "Facebook"),
    "lm.facebook.com": ("/l.php", "u", "Facebook"),
    "l.instagram.com": ("/", "u", "Instagram"),
    "www.google.com": ("/url", "q", "Google"),
    "www.youtube.com": ("/redirect", "q", "YouTube"),
}
TRACKING_PARAMS = ("utm_", "rcm", "trk", "fbclid", "gclid", "igshid", "si")


def unwrap_url(url: str) -> tuple[str, str | None]:
    """Strip app redirect wrappers and tracking params. Returns (url, opened_from platform or None)."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    opened_from = None
    for _ in range(3):
        parts = urlsplit(url)
        wrap = REDIRECT_WRAPPERS.get(parts.netloc.lower())
        if not wrap or not parts.path.startswith(wrap[0]):
            break
        target = dict(parse_qsl(parts.query)).get(wrap[1])
        if not target:
            break
        url, opened_from = target, wrap[2]
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith(TRACKING_PARAMS)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), "")), opened_from


BLOCKED_MARKERS = (
    "just a moment", "enable javascript and cookies", "verify you are human", "checking your browser",
    "attention required", "access denied", "are you a robot", "agree & join linkedin", "sign in to view",
    "please log in", "captcha",
)


def link_facts(url: str) -> str:
    """What a link says by itself: site and query parameters (e.g. bookingID=TEAGFTB)."""
    from urllib.parse import parse_qsl, urlsplit

    parts = urlsplit(url)
    params = "; ".join(f"{k}={v}" for k, v in parse_qsl(parts.query) if len(v) < 80)
    return f"Site: {parts.netloc}; path: {parts.path}" + (f"; parameters: {params}" if params else "")


async def fetch_link_text(url: str) -> str:
    shared_url = url
    url, opened_from = unwrap_url(url)
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; TijoriBot/0.1)"})
        html = r.text[:400_000]
        title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
        body = re.sub(r"<[^>]+>", " ", body)
        body = re.sub(r"\s+", " ", body).strip()
        via = f"Opened from: {opened_from} external link (shared URL: {shared_url})\n" if opened_from else ""
        final = str(r.url)
        head = (title.group(1) if title else "") + " " + body[:1500]
        if r.status_code >= 400 or any(m in head.lower() for m in BLOCKED_MARKERS):
            return (f"URL: {url}\n{via}PAGE NOT READABLE: the site showed a bot check or sign-in wall, not the content. "
                    f"Use only the shared message and the link itself. {link_facts(final if final != url else url)}")
        return f"URL: {url}\n{via}Title: {title.group(1).strip() if title else ''}\n{body[:8000]}"
    except Exception as e:
        return f"URL: {url}\n(could not fetch: {e})"


DATE_KEYS = ("date", "_on", "written", "issued", "created")


def drop_invented_dates(ex: dict, source_text: str | None, now: datetime) -> dict:
    """Gemini sometimes fills an unstated date with today's date. If a date-like field equals today
    and today's date does not appear in the source text, drop it."""
    if not source_text:
        return ex
    src = source_text.lower()
    today_marks = {now.strftime(f).lower() for f in ("%d %b", "%d %B", "%b %d", "%B %d", "%d/%m", "%d-%m", "%Y-%m-%d")}
    today_marks |= {m.lstrip("0") for m in today_marks}
    if any(m in src for m in today_marks):
        return ex
    keep = []
    for f in ex.get("fields") or []:
        key, val = str(f.get("key", "")).lower(), str(f.get("value", "")).lower()
        if any(k in key for k in DATE_KEYS) and any(m in val for m in today_marks):
            continue
        keep.append(f)
    return {**ex, "fields": keep}


def fallback_extraction(item: dict, text: str) -> dict:
    """No Gemini: a usable record for text and links; files cannot be read."""
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return {
        "doc_type": "link" if item.get("url") else "note",
        "title": (first or item.get("context") or "Saved note")[:60],
        "summary": (text or "")[:200],
        "tags": [],
        "fields": [],
        "extracted_text": text or "",
    }


async def process_item(db, item: dict) -> None:
    storage = get_storage()
    now = datetime.now(get_settings().tz)
    data, mime, text = None, item.get("mime_type"), item.get("text")
    thumb_key = None

    if item.get("file_key"):
        data = await storage.get(item["file_key"])
        if item["kind"] == "image":
            thumb = make_thumbnail(data)
            if thumb:
                thumb_key = f"thumbs/{item['_id']}.jpg"
                await storage.put(thumb_key, thumb, "image/jpeg")
        elif item["kind"] == "pdf":
            parsed = pdf_text(data)
            if len(parsed) > 80:  # text PDF: send text, cheaper and more exact
                text, data = parsed, None
        elif mime and mime.startswith("text/"):
            text, data = data.decode("utf-8", errors="replace"), None
    if item.get("url"):
        text = await fetch_link_text(item["url"])
    elif item.get("text"):
        # A shared message often carries the real content behind a link ("Find ticket details here …").
        links = list(dict.fromkeys(re.findall(r"https?://[^\s<>\"')]+", item["text"])))[:2]
        pages = [await fetch_link_text(u) for u in links]
        if pages:
            text = item["text"] + "".join(f"\n\nLINKED PAGE:\n{p}" for p in pages)

    if gemini.available():
        ex = await gemini.extract_item(data=data, mime_type=mime if data else None, text=text,
                                       context=item.get("context"), source=item.get("source"), now=now)
        ex = drop_invented_dates(ex, text if data is None else None, now)
    elif data is None:
        ex = fallback_extraction(item, text or "")
    else:
        raise RuntimeError("GEMINI_API_KEY is not set, so images and scanned PDFs cannot be read")

    update = apply_extraction(item, ex)
    update.update({"status": "ready", "error": None, "updated_at": utcnow()})
    if thumb_key:
        update["thumbnail_key"] = thumb_key
    await db.items.update_one({"_id": item["_id"]}, {"$set": update})
    item = {**item, **update}
    await link_supersedes(db, item)
    await write_chunks(db, item)


async def write_chunks(db, item: dict) -> None:
    await db.item_chunks.delete_many({"item_id": item["_id"]})
    docs = [
        {"_id": new_id("chk"), "item_id": item["_id"], "user_id": item["user_id"], "status": "ready",
         "doc_type": item.get("doc_type"), "event_date": item.get("event_date"), "seq": i, "text": t}
        for i, t in enumerate(chunk_texts(item))
    ]
    if docs:
        await db.item_chunks.insert_many(docs)


async def process_item_now(db, item_id: str) -> None:
    """Serverless mode: claim this item's job (if nobody else holds it) and process it in-request."""
    stale = utcnow() - timedelta(minutes=5)
    job = await db.jobs.find_one_and_update(
        {"item_id": item_id,
         "$or": [{"state": "pending"}, {"state": "running", "locked_at": {"$lt": stale}}]},
        {"$set": {"state": "running", "locked_at": utcnow()}, "$inc": {"attempts": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if job:
        await _run_job(db, job)


async def run_one(db) -> bool:
    job = await claim_job(db)
    if not job:
        return False
    return await _run_job(db, job)


async def _run_job(db, job: dict) -> bool:
    item = await db.items.find_one({"_id": job["item_id"]})
    if not item:
        await db.jobs.update_one({"_id": job["_id"]}, {"$set": {"state": "done"}})
        return True
    try:
        await process_item(db, item)
        await db.jobs.update_one({"_id": job["_id"]}, {"$set": {"state": "done", "error": None}})
    except Exception as e:
        log.exception("Processing %s failed", item["_id"])
        final = job["attempts"] >= get_settings().worker_max_attempts
        await db.jobs.update_one({"_id": job["_id"]},
                                 {"$set": {"state": "failed" if final else "pending", "error": str(e)[:500]}})
        if final:
            await db.items.update_one({"_id": item["_id"]},
                                      {"$set": {"status": "failed", "error": str(e)[:300], "updated_at": utcnow()}})
    return True


async def worker_loop() -> None:
    db = get_db()
    interval = get_settings().worker_poll_seconds
    log.info("Worker started")
    while True:
        try:
            while await run_one(db):
                pass
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Worker loop error")
        _wake.clear()
        try:
            await asyncio.wait_for(_wake.wait(), timeout=interval)
        except asyncio.TimeoutError:
            pass
