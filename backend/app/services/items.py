"""Item records: creation, serialization, chunking and supersede links."""

import re
import secrets
from datetime import datetime, timezone

from app.config import get_settings
from app.services.doctypes import label, normalize
from app.services.sensitive import is_sensitive_field, mask


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def kind_for_mime(mime: str | None) -> str:
    if not mime:
        return "text"
    if mime.startswith("image/"):
        return "image"
    if mime == "application/pdf":
        return "pdf"
    return "document"


def new_item(*, user_id: str, kind: str, source: str | None, context: str | None, file_key: str | None = None,
             mime_type: str | None = None, size_bytes: int | None = None, filename: str | None = None,
             text: str | None = None, url: str | None = None) -> dict:
    now = utcnow()
    return {
        "_id": new_id("itm"), "user_id": user_id, "status": "processing", "kind": kind,
        "mime_type": mime_type, "size_bytes": size_bytes, "filename": filename, "source": source or "manual",
        "context": context, "file_key": file_key, "thumbnail_key": None, "text": text, "url": url,
        "created_at": now, "updated_at": now,
        "doc_type": None, "title": None, "summary": None, "tags": [], "event_date": None, "fields": [],
        "checklist": None, "bullets": None, "ref_ids": {}, "supersedes_item_id": None, "superseded_by": None,
        "error": None,
    }


def normalize_fields(fields: list[dict] | None) -> list[dict]:
    out = []
    for f in fields or []:
        key = re.sub(r"[^a-z0-9_]", "_", str(f.get("key") or f.get("label") or "field").lower()).strip("_")
        lab = str(f.get("label") or key.replace("_", " ").title())
        val = "" if f.get("value") is None else str(f.get("value"))
        if not val:
            continue
        out.append({"key": key, "label": lab, "value": val,
                    "sensitive": bool(f.get("sensitive")) or is_sensitive_field(key, lab, val)})
    return out


def parse_dt(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=get_settings().tz)
    return dt


def apply_extraction(item: dict, ex: dict) -> dict:
    """Map the extractor's JSON onto item fields (returns the $set document)."""
    checklist = ex.get("checklist") or None
    if checklist:
        checklist = [{"text": str(c.get("text", c)) if isinstance(c, dict) else str(c),
                      "done": bool(c.get("done")) if isinstance(c, dict) else False} for c in checklist]
    bullets = [str(b) for b in (ex.get("bullets") or [])][:5] or None
    return {
        "doc_type": normalize(ex.get("doc_type")),
        "title": (ex.get("title") or label(normalize(ex.get("doc_type"))))[:100],
        "summary": ex.get("summary") or "",
        "tags": [str(t).lower() for t in (ex.get("tags") or [])][:6],
        "event_date": parse_dt(ex.get("event_date")),
        "fields": normalize_fields(ex.get("fields")),
        "checklist": checklist,
        "bullets": bullets,
        "ref_ids": {k: v for k, v in (ex.get("ref_ids") or {}).items() if v},
        "extracted_text": (ex.get("extracted_text") or "")[:6000],
    }


def chunk_texts(item: dict) -> list[str]:
    head = [f"{label(item.get('doc_type'))}. {item.get('title') or ''}. {item.get('summary') or ''}"]
    for f in item.get("fields") or []:
        head.append(f"{f['label']}: {'[hidden]' if f.get('sensitive') else f['value']}")
    if item.get("tags"):
        head.append("Tags: " + ", ".join(item["tags"]))
    if item.get("context"):
        head.append("Note: " + item["context"])
    if item.get("checklist"):
        head.append("List: " + ", ".join(c["text"] for c in item["checklist"]))
    if item.get("bullets"):
        head.append("Points: " + "; ".join(item["bullets"]))
    first = "\n".join(head)
    body = item.get("extracted_text") or ""
    chunks = [first + ("\n" + body[:1000] if body else "")]
    rest = body[1000:]
    for i in range(0, len(rest), 1500):
        chunks.append(f"{item.get('title') or ''} (continued)\n{rest[i:i + 1500]}")
    return chunks


def _norm(v) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(v or "").upper())


def ref_keys(item: dict) -> set[str]:
    keys = set()
    refs = dict(item.get("ref_ids") or {})
    for f in item.get("fields") or []:
        if f["key"] in ("pnr", "flight", "flight_number", "booking_id", "pnr_number", "booking_reference"):
            refs.setdefault(f["key"], f["value"])
    for k in ("pnr", "pnr_number", "booking_reference"):
        if refs.get(k):
            keys.add("pnr:" + _norm(refs[k]))
    flight = refs.get("flight") or refs.get("flight_number")
    if flight:
        d = item.get("event_date")
        keys.add("flight:" + _norm(flight) + ":" + (d.date().isoformat() if d else ""))
    return keys


async def link_supersedes(db, item: dict) -> None:
    """A boarding pass supersedes the flight ticket for the same PNR / flight+date."""
    pairs = {"boarding_pass": "flight_ticket", "flight_ticket": "boarding_pass"}
    other_type = pairs.get(item.get("doc_type"))
    if not other_type:
        return
    mine = ref_keys(item)
    if not mine:
        return
    async for other in db.items.find({"user_id": item["user_id"], "doc_type": other_type, "status": "ready",
                                      "_id": {"$ne": item["_id"]}}):
        if mine & ref_keys(other):
            bp, ticket = (item, other) if item["doc_type"] == "boarding_pass" else (other, item)
            await db.items.update_one({"_id": bp["_id"]}, {"$set": {"supersedes_item_id": ticket["_id"]}})
            await db.items.update_one({"_id": ticket["_id"]}, {"$set": {"superseded_by": bp["_id"]}})
            return


def serialize(item: dict) -> dict:
    base = get_settings().public_base_url.rstrip("/")
    iid = item["_id"]
    ev = item.get("event_date")
    return {
        "id": iid,
        "status": item.get("status"),
        "kind": item.get("kind"),
        "mime_type": item.get("mime_type"),
        "size_bytes": item.get("size_bytes"),
        "source": item.get("source"),
        "context": item.get("context"),
        "created_at": item.get("created_at").isoformat() if item.get("created_at") else None,
        "doc_type": item.get("doc_type"),
        "title": item.get("title"),
        "summary": item.get("summary"),
        "tags": item.get("tags") or [],
        "event_date": ev.astimezone(get_settings().tz).isoformat() if isinstance(ev, datetime) else ev,
        "fields": [
            {**f, "masked_value": mask(f["value"]) if f.get("sensitive") else None}
            for f in item.get("fields") or []
        ],
        "checklist": item.get("checklist"),
        "bullets": item.get("bullets"),
        "text": item.get("text"),
        "url": item.get("url"),
        "supersedes_item_id": item.get("supersedes_item_id"),
        "superseded_by": item.get("superseded_by"),
        "thumbnail_url": f"{base}/api/items/{iid}/thumbnail" if item.get("thumbnail_key") else None,
        "file_url": f"{base}/api/items/{iid}/file" if item.get("file_key") else None,
        "error": item.get("error"),
    }


def scoring_view(item: dict) -> dict:
    """Plain dict used by scoring/answers (id instead of _id)."""
    d = dict(item)
    d["id"] = item["_id"]
    return d
