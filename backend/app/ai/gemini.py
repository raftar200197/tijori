"""Gemini: reads saved items and understands queries. All calls return JSON."""

import json
import logging
import re
from collections import Counter
from datetime import datetime
from functools import lru_cache

from app.config import get_settings
from app.services.doctypes import DOC_TYPES

log = logging.getLogger(__name__)


# Gemini calls made by this process, by purpose ("extract" | "parse" | "answer" | "understand").
# Counted once per _generate_json call (not per retry); read by the evals, never by query logic.
CALLS: Counter = Counter()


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


TRANSIENT = ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "high demand")


async def _generate_json(parts: list, *, purpose: str, temperature: float = 0.1, fast: bool = False, timeout: float = 60) -> dict:
    """fast=True: minimal thinking for interactive calls (query path); extraction keeps full reasoning.
    On overload / quota errors (503, 429) it retries once on the fallback model, within the same time budget."""
    import asyncio
    import time

    from google.genai import types

    CALLS[purpose] += 1
    client = _client()
    if client is None:
        raise GeminiUnavailable("GEMINI_API_KEY is not set")
    s = get_settings()
    models = [m for m in dict.fromkeys([s.gemini_model, s.gemini_fallback_model]) if m]
    deadline = time.monotonic() + timeout
    last: Exception | None = None
    for i, model in enumerate(models):
        left = deadline - time.monotonic()
        if left <= 0.3:
            break
        config = types.GenerateContentConfig(
            response_mime_type="application/json", temperature=temperature,
            thinking_config=types.ThinkingConfig(thinking_level="MINIMAL") if fast else None,
        )
        try:
            resp = await asyncio.wait_for(
                client.aio.models.generate_content(model=model, contents=parts, config=config), timeout=left)
            return _parse_json(resp.text)
        except asyncio.TimeoutError as e:
            last = GeminiUnavailable(f"Gemini timed out after {timeout}s")
            break
        except Exception as e:  # quota, overload, network, bad JSON
            last = e
            if not any(t in str(e) for t in TRANSIENT):
                break
            log.warning("Gemini %s busy (%s); %s", model, str(e)[:60], "trying fallback" if i + 1 < len(models) else "giving up")
    raise GeminiUnavailable(str(last)[:300]) from last


EXTRACT_PROMPT = """You read one item a user saved to their personal vault (an image, PDF, text or web page) and return JSON.
Now: {now} ({tz}). Source app: {source}. User's note about it: {context}

Return exactly this JSON shape:
{{
  "doc_type": one of {doc_types},
  "title": "meaningful title, max 90 chars: what it is + what it is for + key specifics (e.g. 'Plumbing invoice for shower head & jet spray repair', 'Dune 3 – PVR Forum, Sat 7:30 PM')",
  "summary": "1–2 sentences",
  "tags": ["3 to 6 lowercase tags, including the category and purpose inferred from the content (e.g. 'plumbing', 'repair' for a shower invoice)"],
  "event_date": "ISO 8601 datetime with offset when the thing happens/is valid (show, flight departure, due date, policy expiry, journey date), else null",
  "fields": [{{"key": "snake_case", "label": "Human label", "value": "value as written", "sensitive": true|false}}],
  "checklist": [{{"text": "item", "done": false}}] or null (only for lists such as groceries),
  "bullets": ["3 to 5 short bullet points"] or null (only for whiteboards / meeting notes / long notes),
  "ref_ids": {{"pnr": null, "flight": null, "booking_id": null}},
  "extracted_text": "all readable text, verbatim, max 3000 chars"
}}

FIELDS — be COMPLETE, not brief. A missing fact cannot be searched later. Capture every fact a person might
ask about: line items with prices, quantities, subtotal and each tax (CGST, SGST, IGST), totals, warranty,
payment mode, every reference number (invoice, policy, challan, CIN, BSR, UTR, bank reference), coverage and
exclusions, deductibles, how to claim, fares per class with availability, durations, days of operation, search
or issue timestamps, links. Combine repeating rows into one field value, e.g.
items = "Shower (₹720.34), HF Gun Major (₹550.85)". Up to 30 fields. Never invent values: only facts present in the item or the user's note. Leave out a
field (e.g. a date) that the item does not state; never use today's date as a stand-in.
Value formats: dates "Wed, 25 Nov 2026"; money "₹1,500.00" as printed; times as printed, keeping AM/PM
("10:15 PM"). If a date has no year, infer it: choose the year in which the printed weekday matches that date,
closest to Now (e.g. "Tue, 24 Nov" seen in Nov 2026 is 2026). Copy names in full ("ENE Repeat", not "ENE").

Use EXACTLY these keys for these types (contract). movie_ticket may add the optional keys listed; the
others take no other fields:
    movie_ticket:  movie, theatre, date, time, seats, booking_id
                   (optional: language_format, screen, tickets, total_amount, ticket_type, booked_on, ticket_link)
  seats = seat numbers only, as listed ("K5, K6, K7"), never the screen; booked_on = the booking site, also
  inferred from the link's domain (bookmyshow.com → BookMyShow, district.in → District, paytm → Paytm)
    pan_card:      name, pan (sensitive), dob
    flight_ticket: flight, route, departure, pnr
    boarding_pass: flight, seat, gate, boarding, pnr
    wifi:          network, username, password (sensitive)
    grocery_list:  no fields — put every item in checklist
    whiteboard:    no fields — put 3 to 5 points in bullets
  Formats: flight = carrier code + number as printed, e.g. "6E-512"; route = "BLR → DEL";
  departure = "Tue, 01 Dec 2026, 06:10"; boarding = boarding time "05:30"; pnr = booking reference
  in capitals. Use the same flight and pnr values on a ticket and its boarding pass.

Use these keys first for these types (add more fields for any other facts present):
    invoice:       store, location, invoice_no, date, items, subtotal, cgst, sgst, igst, total, payment_mode,
                   warranty, store_gstin, store_phone
    tax_challan:   document, name, pan (sensitive), assessment_year, financial_year, tax_type, paid_for, amount,
                   tax, interest, date_of_deposit, mode_of_payment, bank, cin, bank_reference_no, bsr_code,
                   challan_no
    insurance:     insurer, policy_type, policy_number, owner, insured_item (e.g. "KTM Adventure (373cc, Petrol,
                   2021)"), registration_no, chassis_number, policy_start, policy_expiry, insured_value_idv,
                   premium_paid, payment_date, covers, compulsory_deductible, how_to_claim
    job_posting:   platform, shared_by, original_post_by, company, role, team, location, experience,
                   role_focus, skills, apply_link, how_to_apply, job_listing, status (open / no longer accepting
                   applications), posted, url
    website:       type (e.g. "Personal portfolio website"), person (or organisation), headline, current_work,
                   past_companies, research or projects, opened_from, url
    note:          type ("Personal notes"), topic, written_on, points (number of points), key_ideas (the main
                   ideas, condensed, separated by semicolons)
    train_search:  journey_date, status, searched_on, then per route r and train n:
                   route_<r> ("From to To"), route_<r>_train_<n> ("Name (number), From HH:MM to To HH:MM,
                   duration, days it runs"), route_<r>_train_<n>_fares ("3A ₹1,070 (AVL 3), 2A ₹1,470 (WL 48)")
    train_ticket:  train, pnr, journey_date, from, to, departure, arrival, class, coach, seats, passengers, fare
    resume:        name, email, phone, current_role, education, experience, skills, languages
    offer:         brand, brand_category, offer, coupon_code, valid_from, valid_till, conditions, reason, type
                   (e.g. "Promotional image", "Promotional message"); coupon_code "None shown" if absent,
                   valid_till "Not stated" if absent

Document types:
- A boarding pass is "boarding_pass", not "flight_ticket". A CV / resume / biodata is "resume", not "id_card".
  A job opening or hiring post is "job_posting". A personal / company website or portfolio is "website".
  The user's own notes, lists of learnings or book notes are "note" (also fill bullets).
  Sales, discounts, coupon or promo codes are "offer". A booked movie ticket is "movie_ticket" even when it
  arrives as a booking-details page or link (booked_on = BookMyShow, PVR app, …). A shop/service bill or tax invoice is "invoice".
  An income-tax challan / tax payment receipt is "tax_challan".
- A ticket is only "train_ticket" / "flight_ticket" / "movie_ticket" if it is BOOKED (has a PNR, booking ID or
  seats assigned). Screenshots of search results, schedules or fare lists are "train_search" (status:
  "Search results, not booked").

Other rules:
- sensitive=true for passwords, PINs, OTPs, PAN numbers, Aadhaar numbers, bank account and card numbers.
- Links shared from an app: platform = the site (LinkedIn, Instagram, YouTube…); keep every URL in the text.
- If the text says PAGE NOT READABLE, never describe the bot check / sign-in page. Classify and fill fields from
  the shared message, the site and the link parameters (e.g. bookingID → booking_id; bookmyshow.com booking
  details → movie_ticket booked on BookMyShow). Leave out what is not known.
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
    return await _generate_json(parts, purpose="extract")


PARSE_PROMPT = """You parse a spoken or typed query to a personal document vault into a structured search request.
The query may be in any Indian language (Hindi, Marathi, Bengali, Gujarati, Punjabi, Odia, Tamil, Telugu, Kannada,
Malayalam) or English, often code-mixed, in native script or romanized, and may contain speech-recognition errors.
Now: {now} ({tz}), today is {weekday}. Language hint from speech recognition: {hint}.
Last turns of this session (for follow-ups such as "the Saturday one"): {conversation}

Query: "{q}"

Split the query into TARGET (what document the user wants), CUES (soft hints about it) and CONSTRAINTS (hard).
- Cues are soft. Dates are approximate when the user is vague: "last week", "recently", "a couple of weeks ago" give a
  wide range with precision "approximate"; a named day or date is "exact". "I saw it on LinkedIn" is a cue, not a name.
- refers_to: "event" when the date is when the thing happens (flight day, bill date); "saved" when the user says when they
  got, saved or were sent it ("the one I saved last week", "she sent me on Friday"); otherwise "either".
- Hard constraints: named brands, people and places go in "names" (keep multi-word names whole, as written); a kind of
  document the user clearly does NOT want goes in "not_types".
- The specific thing or service the document is about, when the user names one, is also a name, one or two words as
  said ("geyser", "bike", "plumber"): a bill for one thing is not a bill for another. Never the document kind itself
  (bill, ticket, notes, website) or the fact being asked (QR code, number, time, link).
- Conversational filler ("that guy", "the thing", "please show me", "I forgot") is never a name.
- Word traps: a common word is not a name unless the query clearly means one. "Mom" in "photo with Mom" is a person, but
  "Mom" in "the Mom Test book notes" is part of a title.
- "kal" means tomorrow unless the verb is past tense. "weekend" is the coming Saturday-Sunday. A weekday name is its
  next occurrence. Resolve all dates to absolute YYYY-MM-DD using today's date. Weeks run Monday-Sunday; use these
  exact calendar ranges: {anchors}.
- types: ordered, most specific first, only from this list: {doc_types}. Use [] unless the user clearly asked for a
  kind of document; never guess and never use "other". Coupon / promo / discount codes are "offer".
- ask: "show" (find the document), "fact" (a value inside it, put its field name in fact_wanted, e.g. policy_number),
  "list" (several items), "status" (state of something, e.g. is it processed).

Return JSON only:
{{"language": "BCP-47: en-IN, hi-IN (also Hinglish), mr-IN, bn-IN, gu-IN, pa-IN, od-IN, ta-IN, te-IN, kn-IN or ml-IN",
  "script": "ISO 15924 of how the user wrote: Latn, Deva, Telu, Taml, ...",
  "ask": "show | fact | list | status",
  "types": [], "not_types": [],
  "date": {{"from": "YYYY-MM-DD or null", "to": "YYYY-MM-DD or null", "precision": "exact | approximate",
           "refers_to": "event | saved | either"}},
  "names": [], "fact_wanted": "field name or null",
  "unclear": true only if the query is unintelligible}}
"""


def date_anchors(today) -> str:
    """Calendar weeks spelled out, so "last week" on a Monday is the previous Monday-Sunday, not 7 days back."""
    from datetime import timedelta

    mon = today - timedelta(days=today.weekday())
    sat = mon + timedelta(days=5)  # on a Sunday this is yesterday: the weekend in progress
    rng = lambda a, b: f"{a.isoformat()}..{b.isoformat()}"  # noqa: E731
    return (f'this week {rng(mon, mon + timedelta(days=6))}, last week {rng(mon - timedelta(days=7), mon - timedelta(days=1))}, '
            f'next week {rng(mon + timedelta(days=7), mon + timedelta(days=13))}, this weekend {rng(sat, sat + timedelta(days=1))}, '
            f'last weekend {rng(sat - timedelta(days=7), sat - timedelta(days=6))}')


async def parse_query(*, text: str, now: datetime, language_hint: str | None, conversation: list[dict]) -> dict:
    turns = "; ".join(
        f'user: "{str(t.get("query", "")).replace(chr(34), chr(39))[:300]}" -> '
        f'reply: "{str(t.get("reply", "")).replace(chr(34), chr(39))[:300]}"' for t in conversation[-2:]
    ) or "(none)"
    prompt = PARSE_PROMPT.format(
        now=now.isoformat(timespec="minutes"), tz=get_settings().timezone, weekday=now.strftime("%A"),
        anchors=date_anchors(now.date()),
        hint=language_hint or "none", q=text.replace('"', "'"), doc_types=list(DOC_TYPES), conversation=turns,
    )
    out = await _generate_json([prompt], purpose="parse", fast=True, timeout=get_settings().gemini_parse_timeout)
    if isinstance(out, list) and len(out) == 1 and isinstance(out[0], dict):
        out = out[0]  # the model sometimes wraps the object in a one-element array
    return out


LANG_NAMES = {"en-IN": "English", "hi-IN": "Hindi", "mr-IN": "Marathi", "bn-IN": "Bengali", "gu-IN": "Gujarati",
              "pa-IN": "Punjabi", "od-IN": "Odia", "ta-IN": "Tamil", "te-IN": "Telugu", "kn-IN": "Kannada",
              "ml-IN": "Malayalam"}

ANSWER_PROMPT = """Write the reply of a voice assistant that just searched the user's personal vault.
Today: {today}. User asked: "{q}"
Reply in {lang_name} ({lang}), written in the user's own script ({script}): native script if they wrote in it; if they
wrote romanized (Latn), reply romanized the same way (e.g. Hinglish, romanized Telugu). Keep names, IDs, codes and
English nouns they used (bill, ticket, PAN) as they are.
Result band: {band} (high = showing one item; medium = ask the user to choose; low = nothing shown, reason: {reason}).
Items (numbered from 0; sensitive values hidden): {items}
Draft reply: "{draft}"

Items are numbered from 0. Decide which items TRULY match what the user asked (right kind of thing, right
subject, right date if one is asked). A bill for one thing is not a bill for something else the user names; a
ticket for one movie or event is not a ticket for another. Keep an item if it plausibly is what they mean.

Return JSON {{"relevant": [indices of matching items, best first], "answer_text": "...", "speakable_text": "..."}}.
If none match, relevant = [] and the answer says it isn't saved (you may mention the closest item in a few words).
If the user's words fit several items equally, keep ALL of them and ask which one, naming each; never pick one
by guessing. If they ask for something the items don't contain (a QR code, a photo, a field that isn't
listed), say it isn't saved and offer what is (e.g. the ticket link) — never claim to show it.
Rules: each at most 15 words; natural and friendly;
if the user asked for a specific fact (number, code, ID, link, date, time, place, amount, status), state its
value from the items (a link may be the whole answer); compare dates with Today (e.g. an offer that ended);
a field shown as [hidden] exists but is sensitive: say it is on screen, never its value;
NEVER include passwords, PINs, PAN, Aadhaar or other sensitive values; speakable_text is read aloud.
"""


def _public_view(item: dict) -> dict:
    return {
        "doc_type": item.get("doc_type"), "title": item.get("title"), "summary": item.get("summary"),
        "event_date": str(item.get("event_date") or ""),
        "fields": {f["key"]: ("[hidden]" if f.get("sensitive") else f["value"]) for f in item.get("fields") or []},
        "checklist": [c["text"] for c in item.get("checklist") or []] or None,
    }


async def compose_answer(*, query: str, language: str, band: str, reason: str | None, items: list[dict],
                         draft: str, script: str = "Latn") -> dict:
    prompt = ANSWER_PROMPT.format(
        today=datetime.now(get_settings().tz).strftime("%a, %d %b %Y"), q=query.replace('"', "'"), lang=language,
        script=script, lang_name=LANG_NAMES.get(language, "English"), band=band, reason=reason or "-", draft=draft,
        items=json.dumps([_public_view(i) for i in items], ensure_ascii=False, default=str)[:4000],
    )
    return await _generate_json([prompt], purpose="answer", temperature=0.4, fast=True, timeout=get_settings().gemini_query_timeout)
