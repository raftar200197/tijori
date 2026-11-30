"""Short answers (≤15 words) in the user's language, from templates.

Gemini may rephrase these (see ai/gemini.compose_answer); templates are the
fallback and the safety net. Sensitive values never appear in speakable text.
"""

from datetime import datetime

from app.services.doctypes import label
from app.services.sensitive import contains_secret, secret_values

MAX_WORDS = 15

T = {
    "high": {
        "en-IN": "Here's your {x}.",
        "hi-IN": "Yeh raha aapka {x}.",
        "kn-IN": "ಇಗೋ ನಿಮ್ಮ {x}.",
        "te-IN": "ఇదిగో మీ {x}.",
    },
    "high_plural": {
        "en-IN": "Here are your {x}.",
        "hi-IN": "Yeh rahe aapke {x}.",
        "kn-IN": "ಇಗೋ ನಿಮ್ಮ {x}.",
        "te-IN": "ఇదిగో మీ {x}.",
    },
    "high_sensitive_plural": {
        "en-IN": "Your {x} are on screen.",
        "hi-IN": "Aapke {x} screen par hain.",
        "kn-IN": "ನಿಮ್ಮ {x} ಪರದೆಯ ಮೇಲಿದೆ.",
        "te-IN": "మీ {x} స్క్రీన్‌పై ఉన్నాయి.",
    },
    "high_sensitive": {
        "en-IN": "Your {x} is on screen.",
        "hi-IN": "Aapka {x} screen par hai.",
        "kn-IN": "ನಿಮ್ಮ {x} ಪರದೆಯ ಮೇಲಿದೆ.",
        "te-IN": "మీ {x} స్క్రీన్‌పై ఉంది.",
    },
    "list": {
        "en-IN": "The list has: {x}.",
        "hi-IN": "List mein hai: {x}.",
        "kn-IN": "ಪಟ್ಟಿಯಲ್ಲಿ: {x}.",
        "te-IN": "జాబితాలో: {x}.",
    },
    "choose2": {
        "en-IN": "{a} or {b}?",
        "hi-IN": "{a} ya {b}?",
        "kn-IN": "{a} ಅಥವಾ {b}?",
        "te-IN": "{a} లేదా {b}?",
    },
    "choose1": {
        "en-IN": "Is it {a}?",
        "hi-IN": "Kya yeh {a} hai?",
        "kn-IN": "ಇದು {a} ಆ?",
        "te-IN": "ఇది {a} నా?",
    },
    "no_items_of_type": {
        "en-IN": "No {x} saved yet.",
        "hi-IN": "Koi {x} save nahi hai.",
        "kn-IN": "ಯಾವುದೇ {x} ಉಳಿಸಿಲ್ಲ.",
        "te-IN": "ఏ {x} సేవ్ చేయలేదు.",
    },
    "no_match_typed": {
        "en-IN": "Found {x}s, but none match those details.",
        "hi-IN": "{x} mile, par yeh details match nahi hui.",
        "kn-IN": "{x} ಇದೆ, ಆದರೆ ಈ ವಿವರಗಳು ಹೊಂದುತ್ತಿಲ್ಲ.",
        "te-IN": "{x} ఉంది, కానీ ఈ వివరాలు సరిపోలలేదు.",
    },
    "no_match": {
        "en-IN": "Nothing matches that. Try different details.",
        "hi-IN": "Kuch match nahi hua. Thoda aur bataiye.",
        "kn-IN": "ಏನೂ ಹೊಂದಿಕೆಯಾಗಲಿಲ್ಲ. ಬೇರೆ ವಿವರ ಹೇಳಿ.",
        "te-IN": "ఏదీ సరిపోలలేదు. వేరే వివరాలు చెప్పండి.",
    },
    "still_processing": {
        "en-IN": "Your upload is still processing. Ask again shortly.",
        "hi-IN": "Upload abhi process ho raha hai. Thodi der mein poochiye.",
        "kn-IN": "ಅಪ್‌ಲೋಡ್ ಇನ್ನೂ ಪ್ರಕ್ರಿಯೆಯಲ್ಲಿದೆ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಕೇಳಿ.",
        "te-IN": "అప్‌లోడ్ ఇంకా ప్రాసెస్ అవుతోంది. కాసేపట్లో అడగండి.",
    },
    "unclear_speech": {
        "en-IN": "Sorry, I didn't catch that. Please repeat.",
        "hi-IN": "Maaf kijiye, samajh nahi aaya. Phir se boliye.",
        "kn-IN": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.",
        "te-IN": "క్షమించండి, అర్థం కాలేదు. మళ్ళీ చెప్పండి.",
    },
    "next": {
        "en-IN": "Maybe this one: {a}?",
        "hi-IN": "Shayad yeh: {a}?",
        "kn-IN": "ಬಹುಶಃ ಇದು: {a}?",
        "te-IN": "బహుశా ఇది: {a}?",
    },
}


def lang_key(language: str | None) -> str:
    return language if language in T["high"] else "en-IN"


def limit_words(text: str, n: int = MAX_WORDS) -> str:
    words = text.split()
    if len(words) <= n:
        return text
    cut = " ".join(words[:n]).rstrip(",;:")
    return cut if cut[-1:] in ".?!।" else cut + "."


def list_answer(template: str, entries: list[str]) -> str:
    """Read out as many whole list entries as fit in the word limit."""
    taken: list[str] = []
    for e in entries:
        candidate = template.format(x=", ".join([*taken, e]))
        if len(candidate.split()) > MAX_WORDS:
            break
        taken.append(e)
    if not taken:
        return limit_words(template.format(x=entries[0] if entries else ""))
    return template.format(x=", ".join(taken))


def _field(item: dict, *keys: str) -> str | None:
    for f in item.get("fields") or []:
        if f.get("key") in keys and f.get("value") and not f.get("sensitive"):
            return str(f["value"])
    return None


def short_label(item: dict, tz) -> str:
    """A 2–4 word name for an item, e.g. 'Saturday PVR'."""
    day = ""
    ev = item.get("event_date")
    if isinstance(ev, str):
        try:
            ev = datetime.fromisoformat(ev)
        except ValueError:
            ev = None
    if isinstance(ev, datetime):
        day = (ev.astimezone(tz) if ev.tzinfo else ev).strftime("%A")
    place = _field(item, "theatre", "cinema", "venue", "flight", "airline", "flight_number", "train_name", "network")
    if day and place:
        return f"{day} {place.split(',')[0]}"
    if place:
        return f"{label(item.get('doc_type'))} {place.split(',')[0]}"
    words = (item.get("title") or label(item.get("doc_type"))).split()
    return " ".join(words[:4])


def has_sensitive(item: dict) -> bool:
    return any(f.get("sensitive") for f in item.get("fields") or [])


def template_answer(band: str, language: str, results: list[dict], reason: str | None,
                    asked_type: str | None, tz) -> str:
    lk = lang_key(language)
    if band == "high":
        it = results[0]
        x = label(it.get("doc_type"))
        if it.get("checklist"):
            return list_answer(T["list"][lk], [c["text"] for c in it["checklist"]])
        key = "high_sensitive" if has_sensitive(it) else "high"
        if x.endswith(("notes", "details")):
            key += "_plural"
        return limit_words(T[key][lk].format(x=x))
    if band == "medium":
        labels = [short_label(r, tz) for r in results]
        if len(set(labels)) < len(labels):  # e.g. ticket and boarding pass for one flight
            labels = [f"{lab} {label(r.get('doc_type'))}" for lab, r in zip(labels, results)]
        if len(labels) == 1:
            return limit_words(T["choose1"][lk].format(a=labels[0]))
        a = ", ".join(labels[:-1])
        return limit_words(T["choose2"][lk].format(a=a, b=labels[-1]))
    reason = reason or "no_match"
    if reason == "no_items_of_type":
        return limit_words(T["no_items_of_type"][lk].format(x=label(asked_type)))
    if reason == "no_match" and asked_type:
        return limit_words(T["no_match_typed"][lk].format(x=label(asked_type)))
    return limit_words(T[reason][lk])


def next_answer(language: str, item: dict, tz) -> str:
    return limit_words(T["next"][lang_key(language)].format(a=short_label(item, tz)))


def safe_speakable(answer: str, results: list[dict]) -> str:
    """Spoken text must never contain a sensitive value."""
    if contains_secret(answer, secret_values(results)):
        return ""
    return answer
