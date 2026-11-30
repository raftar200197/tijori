from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile

from app.ai import sarvam
from app.config import get_settings
from app.db import get_db
from app.schemas import SpeakRequest
from app.security import rate_limit
from app.services.sensitive import AADHAAR_RE, PAN_RE
from app.services.vocab import vault_keyterms

router = APIRouter(tags=["voice"], dependencies=[Depends(rate_limit("voice"))])
MAX_AUDIO_BYTES = 5 * 1024 * 1024

# Browsers record audio/webm (Chrome, Firefox) or audio/mp4 (Safari). The app's filename is not
# reliable, so the name Sarvam sees is derived from the content type (or the file's magic bytes).
AUDIO_EXT = {"audio/webm": "webm", "video/webm": "webm", "audio/mp4": "m4a", "video/mp4": "m4a",
             "audio/x-m4a": "m4a", "audio/m4a": "m4a", "audio/aac": "aac", "audio/ogg": "ogg",
             "audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav", "audio/x-wav": "wav",
             "audio/wave": "wav", "audio/flac": "flac"}


def audio_kind(content_type: str | None, data: bytes) -> tuple[str, str]:
    """(filename, mime) for Sarvam, from the content type or the file signature."""
    ct = (content_type or "").split(";")[0].strip().lower()
    ext = AUDIO_EXT.get(ct)
    if not ext:
        if data[:4] == b"\x1aE\xdf\xa3":
            ext = "webm"
        elif data[4:8] == b"ftyp":
            ext = "m4a"
        elif data[:4] == b"OggS":
            ext = "ogg"
        elif data[:4] == b"RIFF":
            ext = "wav"
        elif data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
            ext = "mp3"
        else:
            ext = "webm"
    mime = {"webm": "audio/webm", "m4a": "audio/mp4", "aac": "audio/aac", "ogg": "audio/ogg", "mp3": "audio/mpeg",
            "wav": "audio/wav", "flac": "audio/flac"}[ext]
    return f"query.{ext}", mime


@router.post("/voice/transcribe")
async def transcribe(audio: UploadFile = File(...), language_hint: str | None = Form(None)):
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, {"error": "audio_too_large", "message": "Keep recordings under 15 seconds."})
    try:
        filename, mime = audio_kind(audio.content_type, data)
        db = get_db()
        user = get_settings().demo_user_id
        if not language_hint:
            try:
                language_hint = ((await db.settings.find_one({"_id": user})) or {}).get("preferred_language")
            except Exception:
                language_hint = None
        out = await sarvam.transcribe(data, filename, mime, language_hint, await vault_keyterms(db, user))
    except sarvam.SarvamUnavailable:
        raise HTTPException(503, {"error": "voice_unavailable",
                                  "message": "Voice isn't available right now. Please type your question."})
    except sarvam.SarvamError as e:
        raise HTTPException(502, {"error": "stt_failed", "message": str(e)})
    if not out["transcript"]:
        return {**out, "error": "unclear_speech"}
    return out


@router.post("/voice/speak")
async def speak(body: SpeakRequest):
    if PAN_RE.search(body.text.upper()) or AADHAAR_RE.search(body.text):
        raise HTTPException(400, {"error": "sensitive_text", "message": "Sensitive values are never spoken."})
    try:
        audio = await sarvam.speak(body.text, body.language)
    except sarvam.SarvamUnavailable:
        raise HTTPException(503, {"error": "voice_unavailable",
                                  "message": "Voice isn't available right now. Please type your question."})
    except sarvam.SarvamError as e:
        raise HTTPException(502, {"error": "tts_failed", "message": str(e)})
    return Response(content=audio, media_type="audio/mpeg")
