"""Rule-based query understanding.

Used directly when Gemini is unavailable, and to fill gaps in Gemini's output
(dates in particular are resolved here so "kal"/"Saturday"/"weekend" are exact).
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

# (pattern, doc types). Order matters: earlier patterns give the primary type.
TYPE_RULES: list[tuple[str, list[str]]] = [
    (r"boarding\s*pass|ಬೋರ್ಡಿಂಗ್|బోర్డింగ్|बोर्डिंग", ["boarding_pass", "flight_ticket"]),
    (r"\bflight|\bplane\b|\bairline|\bindigo\b|\bvistara\b|air\s*india|ಫ್ಲೈಟ್|ఫ్లైట్|फ्लाइट", ["flight_ticket", "boarding_pass"]),
    (r"\btrains?\b.*\b(options?|fares?|schedules?|timings?|search|kiraya)\b|\b(options?|fares?|schedules?|timings?)\b.*\btrains?\b",
     ["train_search"]),
    (r"\btrain\b|\birctc\b|\brailway|ರೈಲು|రైలు|ट्रेन", ["train_ticket"]),
    (r"\bbus\b", ["bus_ticket"]),
    (r"\bmovie|\bfilm\b|\bcinema|\bpvr\b|\binox\b|\bpicture\b|ಸಿನಿಮಾ|సినిమా|फिल्म|मूवी", ["movie_ticket"]),
    (r"\bjobs?\b|hiring|opening|vacanc|naukri|\bjd\b|नौकरी", ["job_posting"]),
    (r"\bcv\b|resume|résumé|bio-?data|रिज्यूमे|बायोडाटा", ["resume"]),
    (r"\bpan\b|पैन", ["pan_card"]),
    (r"aadha+r|aadhar|आधार", ["aadhaar_card"]),
    (r"grocer|sabzi|sabji|kirana|\bsaa?maa?n\b|ration|किराना|सब्ज़ी|सब्जी", ["grocery_list", "shopping_list"]),
    (r"white\s*board|meeting\s*notes?", ["whiteboard", "meeting_notes"]),
    (r"wi-?fi|\brouter\b|वाईफाई", ["wifi"]),
    (r"password|पासवर्ड", ["wifi", "credentials"]),
    (r"prescription|\bdawa|\bdawai|medicine", ["prescription"]),
    (r"challan|\bitr\b|income\s*tax|tax\s*(paid|payment|receipt)|tax\s*bhara", ["tax_challan"]),
    (r"\bbill\b|invoice", ["invoice", "bill"]),
    (r"receipt", ["receipt"]),
    (r"insurance|\bpolicy\b|\bbima\b", ["insurance"]),
    (r"warranty", ["warranty"]),
    (r"recipe", ["recipe"]),
    (r"coupon|promo\s*code|discount|\boffers?\b|\bsale\b|\bdeal\b|black\s*friday|% ?off\b", ["offer"]),
]

WEEKDAYS: dict[str, int] = {
    "monday": 0, "mon": 0, "somvar": 0, "somwar": 0,
    "tuesday": 1, "tue": 1, "mangalvar": 1, "mangalwar": 1,
    "wednesday": 2, "wed": 2, "budhvar": 2, "budhwar": 2,
    "thursday": 3, "thu": 3, "guruvar": 3, "guruwar": 3, "brihaspativar": 3,
    "friday": 4, "fri": 4, "shukravar": 4, "shukrawar": 4,
    "saturday": 5, "sat": 5, "shanivar": 5, "shaniwar": 5,
    "sunday": 6, "sun": 6, "ravivar": 6, "raviwar": 6, "itvaar": 6, "itwar": 6,
}

STOPWORDS = set(
    """
    a an the is are was were be to of in on for at by with from my me i you your our this that these those it its
    show find get give tell what whats which where when how please can could do does did have has had about
    kya hai ka ki ke ko se mein me mera meri mere hum humara dikhao dikha batao bata tha thi the ne bola boli kaha
    wala wali wale aur ya bhi koi kuch hain ho raha rahi woh wo yeh ye is iss us
    yenu enu nanna thorisu torisu ide illa naa enti chupinchu choopinchu undi ledu
    ticket tickets notes note number details detail
    """.split()
)
DATE_WORDS = set(WEEKDAYS) | {
    "today", "tomorrow", "yesterday", "tonight", "aaj", "kal", "parso", "weekend", "week", "next", "agle", "agla",
    "last", "pichle", "pichla", "naale", "ninne", "repu", "ivala", "ivaala", "eeroju", "ninna",
}

HINGLISH = {"kya", "hai", "ka", "ki", "ke", "mera", "meri", "mere", "dikhao", "batao", "ne", "tha", "thi",
            "kal", "aaj", "wala", "wali", "kahan", "mein", "nahi", "bola", "kaha", "kaun", "kab"}
KANNADA_LATIN = {"yenu", "enu", "nanna", "thorisu", "torisu", "ide", "illa", "beku", "naale", "ninne"}
TELUGU_LATIN = {"naa", "enti", "chupinchu", "choopinchu", "undi", "ledu", "kavali", "repu", "ninna"}
PAST_MARKERS = re.compile(r"\b(tha|thi|the|gaya|gayi|gaye|kiya|ki thi|bheja|bheji|aaya|aayi)\b")


@dataclass
class Understanding:
    text: str
    language: str = "en-IN"
    search_text: str = ""
    doc_types: list[str] = field(default_factory=list)
    date_from: date | None = None
    date_to: date | None = None
    entities: list[str] = field(default_factory=list)
    unclear: bool = False

    def to_dict(self) -> dict:
        return {
            "text": self.search_text,
            "doc_types": self.doc_types,
            "doc_type": self.doc_types[0] if self.doc_types else None,
            "date_from": self.date_from.isoformat() if self.date_from else None,
            "date_to": self.date_to.isoformat() if self.date_to else None,
            "entities": self.entities,
        }


def tokenize(text: str) -> list[str]:
    return re.findall(r"[\wऀ-ॿఀ-౿ಀ-೿]+", (text or "").lower())


def detect_language(text: str) -> str:
    if re.search(r"[ಀ-೿]", text):
        return "kn-IN"
    if re.search(r"[ఀ-౿]", text):
        return "te-IN"
    if re.search(r"[ऀ-ॿ]", text):
        return "hi-IN"
    toks = set(tokenize(text))
    if toks & KANNADA_LATIN:
        return "kn-IN"
    if toks & TELUGU_LATIN:
        return "te-IN"
    if toks & HINGLISH:
        return "hi-IN"
    return "en-IN"


def detect_doc_types(text: str) -> list[str]:
    t = (text or "").lower()
    out: list[str] = []
    for pattern, types in TYPE_RULES:
        if re.search(pattern, t):
            for ty in types:
                if ty not in out:
                    out.append(ty)
    return out


def _upcoming(today: date, weekday: int, weeks_ahead: int = 0) -> date:
    return today + timedelta(days=(weekday - today.weekday()) % 7 + 7 * weeks_ahead)


def resolve_dates(text: str, today: date) -> tuple[date | None, date | None]:
    t = (text or "").lower()
    toks = tokenize(t)
    next_week = bool(re.search(r"\b(next|agle|agla|agli)\b", t))
    last_week = bool(re.search(r"\b(last|pichle|pichla|pichli)\b", t))

    if "weekend" in toks:
        sat = _upcoming(today, 5)
        if today.weekday() == 6:  # Sunday: "this weekend" is the current one
            sat = today - timedelta(days=1)
        if next_week:
            sat += timedelta(days=7)
        if last_week:
            sat -= timedelta(days=7)
        return sat, sat + timedelta(days=1)

    for tok in toks:
        if tok in WEEKDAYS:
            d = _upcoming(today, WEEKDAYS[tok])
            if next_week:
                d += timedelta(days=7)
            if last_week:
                d -= timedelta(days=7)
            return d, d

    if {"today", "aaj", "tonight", "ivala", "ivaala", "eeroju"} & set(toks):
        return today, today
    if {"tomorrow", "naale", "repu"} & set(toks):
        return today + timedelta(days=1), today + timedelta(days=1)
    if {"yesterday", "ninne", "ninna"} & set(toks):
        return today - timedelta(days=1), today - timedelta(days=1)
    if "kal" in toks:  # Hindi "kal" = tomorrow or yesterday; tense decides
        d = today - timedelta(days=1) if PAST_MARKERS.search(t) else today + timedelta(days=1)
        return d, d
    if "parso" in toks:
        d = today - timedelta(days=2) if PAST_MARKERS.search(t) else today + timedelta(days=2)
        return d, d
    if re.search(r"\b(this|is)\s+week\b", t):
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    return None, None


def understand_rules(text: str, now: datetime, language_hint: str | None = None) -> Understanding:
    text = (text or "").strip()
    u = Understanding(text=text)
    if not text or len(tokenize(text)) == 0:
        u.unclear = True
        return u
    u.language = language_hint if language_hint and language_hint != "unknown" else detect_language(text)
    u.doc_types = detect_doc_types(text)
    u.date_from, u.date_to = resolve_dates(text, now.date())
    toks = tokenize(text)
    content = [t for t in toks if t not in STOPWORDS and t not in DATE_WORDS]
    u.search_text = " ".join(content) or text
    type_words = set()
    for pattern, _ in TYPE_RULES:
        type_words |= {t for t in content if re.search(pattern, t)}
    u.entities = [t for t in content if t not in type_words and len(t) > 2][:5]
    return u
