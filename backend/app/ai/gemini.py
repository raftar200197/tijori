"""Gemini: reads saved items and understands queries. All calls return JSON."""

import json
import logging
import re
from datetime import datetime
from functools import lru_cache

from app.config import get_settings
from app.services.doctypes import DOC_TYPES

log = logging.getLogger(__name__)


class GeminiUnavailable(Exception):
    pass


@lru_cache
def _client():
    from google import genai

    key = get_settings().gemini_api_key
    if not key:
        return None
    return genai.Client(api_key=key)


def available() -> bool:
    return _client() is not None


def _parse_json(text: str) -> dict:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return json.loads(t)


async def _generate_json(parts: list, temperature: float = 0.1, fast: bool = False, timeout: float = 60) -> dict:
    """fast=True: minimal thinking for interactive calls (query path); extraction keeps full reasoning."""
    import asyncio

    from google.genai import types

    client = _client()
    if client is None:
        raise GeminiUnavailable("GEMINI_API_KEY is not set")
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=temperature,
        thinking_config=types.ThinkingConfig(thinking_level="MINIMAL") if fast else None,
    )
    try:
        resp = await asyncio.wait_for(
            client.aio.models.generate_content(model=get_settings().gemini_model, contents=parts, config=config),
            timeout=timeout,
        )
        return _parse_json(resp.text)
    except asyncio.TimeoutError as e:
        raise GeminiUnavailable(f"Gemini timed out after {timeout}s") from e
    except Exception as e:  # quota, overload, network, bad JSON
        raise GeminiUnavailable(str(e)) from e


EXTRACT_PROMPT = """You read one item a user saved to their personal vault (an image, PDF, text or web page) and return JSON.
Now: {now} ({tz}). Source app: {source}. User's note about it: {context}

Return exactly this JSON shape:
{{
  "doc_type": one of {doc_types},
  "title": "meaningful title, max 60 chars, include key specifics (e.g. 'Dune 3 – PVR Forum, Sat 7:30 PM')",
  "summary": "1–2 sentences",
  "tags": ["3 to 6 lowercase tags"],
  "event_date": "ISO 8601 datetime with offset when the thing happens/is valid (show, flight departure, due date), else null",
  "fields": [{{"key": "snake_case", "label": "Human label", "value": "exact value as written", "sensitive": true|false}}],
  "checklist": [{{"text": "item", "done": false}}] or null (only for lists such as groceries),
  "bullets": ["3 to 5 short bullet points"] or null (only for whiteboards / meeting notes / long notes),
  "ref_ids": {{"pnr": null, "flight": null, "booking_id": null}},
  "extracted_text": "all readable text, verbatim, max 3000 chars"
}}

Rules:
- Use EXACTLY these field keys for these types (no other fields for them):
    movie_ticket:  movie, theatre, date, time, seats, booking_id
    pan_card:      name, pan (sensitive), dob
    flight_ticket: flight, route, departure, pnr
    boarding_pass: flight, seat, gate, boarding, pnr
    wifi:          network, username, password (sensitive)
    grocery_list:  no fields — put every item in checklist
    whiteboard:    no fields — put 3 to 5 points in bullets
  Formats: flight = carrier code + number as printed, e.g. "6E-512"; route = "BLR → DEL";
  departure = "Tue, 01 Dec 2026, 06:10"; boarding = boarding time "05:30"; pnr = booking reference
  in capitals. Use the same flight and pnr values on a ticket and its boarding pass.
- Other types: extract every useful key fact as a snake_case field (names, numbers, dates, places, IDs).
  Resumes: name, email, phone, current role, education, experience, skills, languages.
- sensitive=true for passwords, PINs, OTPs, PAN numbers, Aadhaar numbers, bank/card numbers.
- A boarding pass is "boarding_pass", not "flight_ticket". A CV / resume / biodata is "resume", not "id_card". A job opening or hiring post is "job_posting".
- Use the user's note to fill gaps (e.g. who sent it, what it is for). Resolve relative dates against Now.
- Handwriting: read carefully; keep the original language/script of list items.
"""


async def extract_item(*, data: bytes | None, mime_type: str | None, text: str | None, context: str | None,
                       source: str | None, now: datetime) -> dict:
    from google.genai import types

    prompt = EXTRACT_PROMPT.format(
        now=now.isoformat(timespec="minutes"), tz=get_settings().timezone, source=source or "unknown",
        context=context or "(none)", doc_types=list(DOC_TYPES),
    )
    parts: list = [prompt]
    if data is not None and mime_type:
        parts.append(types.Part.from_bytes(data=data, mime_type=mime_type))
    if text:
        parts.append(f"ITEM TEXT:\n{text[:20000]}")
    return await _generate_json(parts)


UNDERSTAND_PROMPT = """You turn a spoken query to a personal document vault into search filters. The query may be
English, Hindi, Kannada, Telugu or code-mixed, possibly romanized, and may contain speech-recognition errors.
Now: {now} ({tz}), today is {weekday}. Language hint from speech recognition: {hint}.

Query: "{q}"

Return JSON:
{{
  "language": "BCP-47 code of the query language: hi-IN (also for Hinglish), en-IN, kn-IN or te-IN",
  "search_text": "short normalized English search phrase; keep names and entities as spoken",
  "doc_types": [ordered list of matching types from {doc_types}; most specific first; [] if none implied],
  "date_from": "YYYY-MM-DD or null", "date_to": "YYYY-MM-DD or null",
  "entities": ["names, places, brands, topics mentioned, e.g. 'PVR', 'mom', 'metric'"],
  "unclear": true only if the query is unintelligible
}}
Rules: "kal" means tomorrow unless the verb is past tense. "weekend" is the coming Saturday–Sunday.
A weekday name means its next occurrence (today if it is today). "boarding pass" → ["boarding_pass","flight_ticket"].
"""


async def understand_query(text: str, now: datetime, language_hint: str | None) -> dict:
    prompt = UNDERSTAND_PROMPT.format(
        now=now.isoformat(timespec="minutes"), tz=get_settings().timezone, weekday=now.strftime("%A"),
        hint=language_hint or "none", q=text.replace('"', "'"), doc_types=list(DOC_TYPES),
    )
    return await _generate_json([prompt], fast=True, timeout=get_settings().gemini_query_timeout)


ANSWER_PROMPT = """Write the reply of a voice assistant that just searched the user's personal vault.
User asked: "{q}"   Language to reply in: {lang} (for hi-IN use romanized Hinglish like the user).
Result band: {band} (high = showing one item; medium = ask the user to choose; low = nothing shown, reason: {reason}).
Items (sensitive values removed): {items}
Draft reply: "{draft}"

Return JSON {{"answer_text": "...", "speakable_text": "..."}}.
Rules: each at most 15 words; natural and friendly; for medium, name the options so the user can pick by voice;
NEVER include passwords, PINs, PAN, Aadhaar or other sensitive values; speakable_text is read aloud.
"""


def _public_view(item: dict) -> dict:
    return {
        "doc_type": item.get("doc_type"), "title": item.get("title"), "summary": item.get("summary"),
        "event_date": str(item.get("event_date") or ""),
        "fields": {f["key"]: f["value"] for f in item.get("fields") or [] if not f.get("sensitive")},
        "checklist": [c["text"] for c in item.get("checklist") or []] or None,
    }


async def compose_answer(*, query: str, language: str, band: str, reason: str | None, items: list[dict],
                         draft: str) -> dict:
    prompt = ANSWER_PROMPT.format(
        q=query.replace('"', "'"), lang=language, band=band, reason=reason or "-", draft=draft,
        items=json.dumps([_public_view(i) for i in items], ensure_ascii=False, default=str)[:4000],
    )
    return await _generate_json([prompt], temperature=0.4, fast=True, timeout=get_settings().gemini_query_timeout)
