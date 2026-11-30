import mimetypes
import secrets
from datetime import datetime
from fastapi import Depends
from app.security import rate_limit

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, RedirectResponse

from app.config import get_settings
from app.db import get_db
from app.schemas import CreateItemRequest, UploadUrlRequest
from app.services.items import kind_for_mime, new_item, serialize
from app.services.worker import enqueue, process_item_now
from app.storage import LocalStorage, get_storage

router = APIRouter(tags=["dump"])

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}


def _too_large() -> HTTPException:
    max_b = get_settings().max_upload_bytes
    return HTTPException(413, {"error": "file_too_large",
                               "message": "File is over 5 MB. Please compress it and try again.",
                               "max_bytes": max_b})


def _check_type(mime: str | None) -> str:
    m = (mime or "").split(";")[0].strip().lower()
    if m == "image/jpg":
        m = "image/jpeg"
    if m not in ALLOWED_TYPES:
        raise HTTPException(415, {"error": "unsupported_type", "message": "That file type isn't supported yet."})
    return m


def _file_key(user_id: str, filename: str, mime: str) -> str:
    ext = (filename.rsplit(".", 1)[-1].lower() if "." in filename else "") or \
          (mimetypes.guess_extension(mime) or ".bin").lstrip(".")
    now = datetime.now()
    return f"uploads/{user_id}/{now:%Y/%m}/{secrets.token_hex(8)}.{ext}"


async def _context_from_audio(key: str | None, text: str | None) -> str | None:
    if not key:
        return text
    from app.ai import sarvam

    try:
        audio = await get_storage().get(key)
        out = await sarvam.transcribe(audio, key.rsplit("/", 1)[-1], "application/octet-stream", None)
        spoken = out["transcript"]
    except Exception:
        spoken = ""
    return " ".join(p for p in (text, spoken) if p) or None


@router.post("/items/upload-url", dependencies=[Depends(rate_limit("upload"))])
async def upload_url(body: UploadUrlRequest):
    s = get_settings()
    if body.size_bytes > s.max_upload_bytes:
        raise _too_large()
    mime = _check_type(body.mime_type)
    key = _file_key(s.demo_user_id, body.filename, mime)
    return {"file_key": key, "upload_url": get_storage().presign_put(key, mime), "expires_in": 600,
            "method": "PUT", "headers": {"Content-Type": mime}}


async def _queue(db, item_id: str, background: BackgroundTasks) -> None:
    await enqueue(db, item_id)
    if get_settings().inline_worker:
        # Serverless: start right after the response. If the platform freezes the function,
        # the next GET /items/{id} poll picks the job up instead.
        background.add_task(process_item_now, db, item_id)


@router.post("/items", status_code=202, dependencies=[Depends(rate_limit("upload"))])
async def create_item(body: CreateItemRequest, background: BackgroundTasks):
    s = get_settings()
    db = get_db()
    provided = [x for x in (body.file_key, body.text, body.url) if x]
    if len(provided) != 1:
        raise HTTPException(400, {"error": "bad_request", "message": "Send exactly one of file_key, text or url."})
    context = await _context_from_audio(body.context_audio_key, body.context_text)
    if body.file_key:
        size = await get_storage().size(body.file_key)
        if size is None:
            raise HTTPException(400, {"error": "file_missing", "message": "Upload the file before creating the item."})
        if size > s.max_upload_bytes:
            await get_storage().delete(body.file_key)
            raise _too_large()
        mime = _check_type(body.mime_type or mimetypes.guess_type(body.file_key)[0])
        item = new_item(user_id=s.demo_user_id, kind=kind_for_mime(mime), source=body.source, context=context,
                        file_key=body.file_key, mime_type=mime, size_bytes=size, filename=body.filename)
    elif body.url:
        item = new_item(user_id=s.demo_user_id, kind="link", source=body.source, context=context, url=body.url)
    else:
        item = new_item(user_id=s.demo_user_id, kind="text", source=body.source, context=context, text=body.text)
    await db.items.insert_one(item)
    await _queue(db, item["_id"], background)
    return {"item": serialize(item)}


@router.post("/items/upload", status_code=202, dependencies=[Depends(rate_limit("upload"))])
async def upload_and_create(background: BackgroundTasks, file: UploadFile = File(...),
                            source: str = Form("manual"), context_text: str | None = Form(None)):
    """One-shot multipart upload (simpler than presigned URLs for the share sheet)."""
    s = get_settings()
    data = await file.read(s.max_upload_bytes + 1)
    if len(data) > s.max_upload_bytes:
        raise _too_large()
    mime = _check_type(file.content_type if file.content_type not in (None, "", "application/octet-stream")
                       else mimetypes.guess_type(file.filename or "")[0])
    key = _file_key(s.demo_user_id, file.filename or "upload", mime)
    await get_storage().put(key, data, mime)
    db = get_db()
    item = new_item(user_id=s.demo_user_id, kind=kind_for_mime(mime), source=source, context=context_text,
                    file_key=key, mime_type=mime, size_bytes=len(data), filename=file.filename)
    await db.items.insert_one(item)
    await _queue(db, item["_id"], background)
    return {"item": serialize(item)}


@router.get("/items", dependencies=[Depends(rate_limit("read"))])
async def list_items(cursor: str | None = None, limit: int = 30):
    s = get_settings()
    q: dict = {"user_id": s.demo_user_id}
    if cursor:
        try:
            q["created_at"] = {"$lt": datetime.fromisoformat(cursor)}
        except ValueError:
            raise HTTPException(400, {"error": "bad_cursor"})
    limit = max(1, min(limit, 100))
    rows = [i async for i in get_db().items.find(q).sort("created_at", -1).limit(limit + 1)]
    nxt = rows[limit - 1]["created_at"].isoformat() if len(rows) > limit else None
    return {"items": [serialize(i) for i in rows[:limit]], "next_cursor": nxt}


async def _get(item_id: str) -> dict:
    item = await get_db().items.find_one({"_id": item_id, "user_id": get_settings().demo_user_id})
    if not item:
        raise HTTPException(404, {"error": "not_found"})
    return item


@router.get("/items/{item_id}", dependencies=[Depends(rate_limit("read"))])
async def get_item(item_id: str):
    item = await _get(item_id)
    if item.get("status") == "processing" and get_settings().inline_worker:
        await process_item_now(get_db(), item_id)  # serverless: the status poll does the work
        item = await _get(item_id)
    return serialize(item)


def _serve(key: str, filename: str | None = None):
    storage = get_storage()
    if isinstance(storage, LocalStorage):
        path = storage.path(key)
        if not path.exists():
            raise HTTPException(404, {"error": "file_missing"})
        return FileResponse(path, filename=filename, content_disposition_type="inline")
    return RedirectResponse(storage.presign_get(key), status_code=302)


@router.get("/items/{item_id}/file", dependencies=[Depends(rate_limit("read"))])
async def get_file(item_id: str):
    item = await _get(item_id)
    if not item.get("file_key"):
        raise HTTPException(404, {"error": "no_file"})
    return _serve(item["file_key"], item.get("filename"))


@router.get("/items/{item_id}/thumbnail", dependencies=[Depends(rate_limit("read"))])
async def get_thumbnail(item_id: str):
    item = await _get(item_id)
    key = item.get("thumbnail_key") or (item.get("file_key") if item.get("kind") == "image" else None)
    if not key:
        raise HTTPException(404, {"error": "no_thumbnail"})
    return _serve(key)


@router.delete("/items/{item_id}", status_code=204, dependencies=[Depends(rate_limit("write"))])
async def delete_item(item_id: str):
    item = await _get(item_id)
    db = get_db()
    storage = get_storage()
    for key in (item.get("file_key"), item.get("thumbnail_key")):
        if key:
            try:
                await storage.delete(key)
            except Exception:
                pass
    await db.item_chunks.delete_many({"item_id": item_id})
    await db.jobs.delete_many({"item_id": item_id})
    await db.items.update_many({"superseded_by": item_id}, {"$set": {"superseded_by": None}})
    await db.items.update_many({"supersedes_item_id": item_id}, {"$set": {"supersedes_item_id": None}})
    await db.items.delete_one({"_id": item_id})
    return Response(status_code=204)


# Local-disk storage mode only: stands in for R2 presigned URLs.
@router.put("/local-files/{key:path}", include_in_schema=False, dependencies=[Depends(rate_limit("upload"))])
async def local_put(key: str, request: Request):
    storage = get_storage()
    if not isinstance(storage, LocalStorage):
        raise HTTPException(404)
    data = await request.body()
    if len(data) > get_settings().max_upload_bytes:
        raise _too_large()
    await storage.put(key, data, request.headers.get("content-type", ""))
    return Response(status_code=200)


@router.get("/local-files/{key:path}", include_in_schema=False, dependencies=[Depends(rate_limit("read"))])
async def local_get(key: str):
    if not isinstance(get_storage(), LocalStorage):
        raise HTTPException(404)
    return _serve(key)
