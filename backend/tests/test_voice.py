import asyncio
import json

import httpx

from app.ai import sarvam
from app.config import get_settings
from app.services.vocab import keyterms_from_items, vault_keyterms


def test_keyterms_from_items():
    items = [{"title": "Discount offer from The Whole Truth", "fields": [{"key": "brand", "value": "The Whole Truth"},
              {"key": "pan", "value": "ABCPS1234K", "sensitive": True}]},
             {"title": "ENE Repeat movie ticket", "fields": [{"key": "theatre", "value": "PVR: Nexus, Koramangala"}]}]
    terms = keyterms_from_items(items)
    assert "The Whole Truth" in terms and "PVR: Nexus" in terms and "Koramangala" in terms and "ABCPS1234K" not in terms


def test_keyterms_empty_vault():
    assert keyterms_from_items([]) == []


def test_keyterms_sensitive_and_limit():
    items = [{"title": "x", "fields": [{"key": "company", "value": "Secret", "sensitive": True}]}]
    assert "Secret" not in keyterms_from_items(items)
    many = [{"title": "t", "fields": [{"key": "company", "value": f"Co{i}"}]} for i in range(100)]
    assert len(keyterms_from_items(many, limit=10)) == 10


def test_vault_keyterms_never_raises():
    class Boom:
        @property
        def items(self):
            raise RuntimeError("db down")
    assert asyncio.run(vault_keyterms(Boom(), "u")) == []


class FakeResp:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, json.dumps(body)

    def json(self):
        return self._body


def _patch(monkeypatch, responses):
    calls = []

    async def fake_post(self, url, **kw):
        calls.append((url, kw))
        return responses[len(calls) - 1]
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    s = get_settings()
    monkeypatch.setattr(s, "sarvam_api_key", "test-key")
    monkeypatch.setattr(s, "sarvam_stt_mode", "codemix")  # backend/.env may still pin older values
    monkeypatch.setattr(s, "sarvam_tts_model", "bulbul:v4-flash")
    return calls


def test_transcribe_sends_codemix_and_keyterms(monkeypatch):
    calls = _patch(monkeypatch, [FakeResp(200, {"transcript": "hi", "language_code": "hi-IN"})])
    asyncio.run(sarvam.transcribe(b"x", "a.webm", "audio/webm", "hi-IN", ["DoorDash"]))
    data = calls[0][1]["data"]
    assert data["mode"] == "codemix" and json.loads(data["keyterms"]) == ["DoorDash"]
    assert data["language_code"] == "hi-IN"
    calls = _patch(monkeypatch, [FakeResp(200, {"transcript": "hi"})])
    asyncio.run(sarvam.transcribe(b"x", "a.webm", "audio/webm", None))
    assert "keyterms" not in calls[0][1]["data"]


def test_speak_falls_back_on_400(monkeypatch):
    import base64
    audio = base64.b64encode(b"mp3").decode()
    calls = _patch(monkeypatch, [FakeResp(400, {"error": "bad speaker"}), FakeResp(200, {"audios": [audio]})])
    assert asyncio.run(sarvam.speak("namaste", "hi-IN")) == b"mp3"
    assert calls[0][1]["json"]["model"] == "bulbul:v4-flash"
    assert calls[0][1]["json"]["speaker"] == "kabir_hi_conversational"
    assert calls[1][1]["json"]["model"] == "bulbul:v3" and calls[1][1]["json"]["speaker"] == "shubh"


def test_keyterms_split_on_commas_and_semicolons():
    items = [{"title": "x", "fields": [{"key": "theatre", "value": "PVR: Nexus, Koramangala"},
                                       {"key": "brand", "value": "Amul; Nestle"}]}]
    terms = keyterms_from_items(items)
    assert "PVR: Nexus" in terms and "Koramangala" in terms and "Amul" in terms and "Nestle" in terms
    assert not any("," in t or ";" in t for t in terms)


def test_transcribe_retries_without_keyterms_on_400(monkeypatch):
    calls = _patch(monkeypatch, [FakeResp(400, {"error": "bad keyterms"}),
                                 FakeResp(200, {"transcript": "namaste", "language_code": "hi-IN"})])
    out = asyncio.run(sarvam.transcribe(b"x", "a.webm", "audio/webm", None, ["DoorDash", "a, b"]))
    assert out["transcript"] == "namaste" and len(calls) == 2
    assert "keyterms" not in calls[1][1]["data"]
