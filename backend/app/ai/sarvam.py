"""Sarvam AI speech-to-text and text-to-speech (REST)."""

import base64
import json
import logging

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

BASE = "https://api.sarvam.ai"
TTS_LANGS = {"bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN"}


class SarvamUnavailable(Exception):
    pass


class SarvamError(Exception):
    pass


def _headers() -> dict:
    key = get_settings().sarvam_api_key
    if not key:
        raise SarvamUnavailable("SARVAM_API_KEY is not set")
    return {"api-subscription-key": key}


async def transcribe(audio: bytes, filename: str, content_type: str, language_hint: str | None,
                     keyterms: list[str] | None = None) -> dict:
    s = get_settings()
    data = {
        "model": s.sarvam_stt_model,
        "mode": s.sarvam_stt_mode,
        "language_code": language_hint or "unknown",
    }
    terms = [t for t in (keyterms or []) if t and "," not in t and ";" not in t]
    if terms:
        data["keyterms"] = json.dumps(terms, ensure_ascii=False)
    files = {"file": (filename or "audio.webm", audio, content_type or "application/octet-stream")}
    async with httpx.AsyncClient(timeout=45) as client:
        r = await client.post(f"{BASE}/speech-to-text", headers=_headers(), data=data, files=files)
        if r.status_code == 400 and "keyterms" in data:
            # Keyterms are only hints: if Sarvam rejects them, transcribe without them.
            log.warning("Sarvam rejected keyterms, retrying without: %s", r.text[:200])
            data.pop("keyterms")
            r = await client.post(f"{BASE}/speech-to-text", headers=_headers(), data=data, files=files)
    if r.status_code >= 400:
        raise SarvamError(f"Sarvam STT {r.status_code}: {r.text[:300]}")
    out = r.json()
    return {
        "transcript": (out.get("transcript") or "").strip(),
        "language": out.get("language_code"),
        "confidence": out.get("language_probability"),
    }


async def speak(text: str, language: str) -> bytes:
    s = get_settings()
    lang = language if language in TTS_LANGS else "en-IN"
    payload = {
        "text": text[:2500],
        "language_code": lang,
        "model": s.sarvam_tts_model,
        "speaker": s.sarvam_tts_speakers.get(lang) or s.sarvam_tts_speaker,
        "output_audio_codec": "mp3",
        "speech_sample_rate": 22050,
    }
    if lang not in s.sarvam_tts_speakers:  # no v4-flash voice for this language
        payload["model"] = "bulbul:v3"
    async with httpx.AsyncClient(timeout=45) as client:
        r = await client.post(f"{BASE}/text-to-speech", headers=_headers(), json=payload)
        if r.status_code == 400 and payload["model"] != "bulbul:v3":
            payload = {**payload, "model": "bulbul:v3", "speaker": "shubh"}
            r = await client.post(f"{BASE}/text-to-speech", headers=_headers(), json=payload)
    if r.status_code >= 400:
        raise SarvamError(f"Sarvam TTS {r.status_code}: {r.text[:300]}")
    audios = r.json().get("audios") or []
    if not audios:
        raise SarvamError("Sarvam TTS returned no audio")
    return base64.b64decode(audios[0])


async def identify_language(text: str, timeout: float = 3.0) -> tuple[str, str] | None:
    """(language_code, script_code) for typed text, e.g. ("te-IN", "Latn") for romanized Telugu."""
    if not get_settings().sarvam_api_key or not (text or "").strip():
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(f"{BASE}/text-lid", headers=_headers(), json={"input": text[:1000]})
        if r.status_code >= 400:
            return None
        out = r.json()
        return out.get("language_code"), out.get("script_code")
    except (httpx.HTTPError, ValueError):
        return None
