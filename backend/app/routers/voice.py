from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile

from app.ai import sarvam
from app.schemas import SpeakRequest
from app.security import rate_limit
from app.services.sensitive import AADHAAR_RE, PAN_RE

router = APIRouter(tags=["voice"], dependencies=[Depends(rate_limit("voice"))])
MAX_AUDIO_BYTES = 5 * 1024 * 1024


@router.post("/voice/transcribe")
async def transcribe(audio: UploadFile = File(...), language_hint: str | None = Form(None)):
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, {"error": "audio_too_large", "message": "Keep recordings under 15 seconds."})
    try:
        out = await sarvam.transcribe(data, audio.filename or "audio.webm", audio.content_type or "", language_hint)
    except sarvam.SarvamUnavailable as e:
        raise HTTPException(503, {"error": "voice_unavailable", "message": str(e)})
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
    except sarvam.SarvamUnavailable as e:
        raise HTTPException(503, {"error": "voice_unavailable", "message": str(e)})
    except sarvam.SarvamError as e:
        raise HTTPException(502, {"error": "tts_failed", "message": str(e)})
    return Response(content=audio, media_type="audio/mpeg")
