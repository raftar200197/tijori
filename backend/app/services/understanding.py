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
    (r"\btrains?\b.*\b(tickets?|tkts?|pnr|booking|booked)\b|\b(tickets?|tkts?|pnr)\b.*\btrains?\b|\birctc\b",
     ["train_ticket"]),
    (r"^(?!.*\b(tickets?|tkts?|pnr|booking|booked)\b).*(\btrains?\b|\brailway|ರೈಲು|రైలు|ट्रेन)",
     ["train_search", "train_ticket"]),
    (r"\bbus\b", ["bus_ticket"]),
    (r"\bmovie|\bfilm\b|\bcinema|\bpvr\b|\binox\b|\bpicture\b|ಸಿನಿಮಾ|సినిమా|फिल्म|मूवी", ["movie_ticket"]),
    (r"\bjobs?\b|hiring|opening|vacanc|naukri|\bjd\b|नौकरी", ["job_posting"]),
    (r"website|\bportfolio\b|\bsite\b", ["website"]),
    (r"\bcv\b|resume|résumé|bio-?data|रिज्यूमे|बायोडाटा", ["resume"]),
    (r"\bpan\b|पैन", ["pan_card"]),
    (r"aadha+r|aadhar|आधार", ["aadhaar_card"]),
    (r"grocer|sabzi|sabji|kirana|\bsaa?maa?n\b|ration|किराना|सब्ज़ी|सब्जी", ["grocery_list", "shopping_list"]),
    (r"white\s*board|meeting\s*notes?", ["whiteboard", "meeting_notes"]),
    (r"\bnotes?\b", ["note"]),
    (r"\brc\b|registration\s+certificate", ["vehicle_rc"]),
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

# Applied only when no specific rule matched ("show the QR code for my ticket").
GENERIC_RULES: list[tuple[str, list[str]]] = [
    (r"\btickets?\b|\btkts?\b", ["movie_ticket", "event_ticket", "flight_ticket", "train_ticket", "bus_ticket"]),
    (r"\bcodes?\b", ["offer"]),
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
    ticket tickets tkt tkts notes note number details detail there should would could will need want share give
    bring up send tell please supposed also all any and or but so uh um hmm like just really actually
    who whom whose he she his her him they them their theirs we you your yours it this that these those
    someone something somebody thing things stuff guy guys person people one ones some
    know knew forgot forget remember recall think thought name named called retrieve find fetch look looking
    shared saved sent got get gave there here then than very much many lot bit kind sort way
    """.split()
)
DATE_WORDS = set(WEEKDAYS) | {
    "today", "tomorrow", "yesterday", "tonight", "aaj", "kal", "parso", "weekend", "week", "next", "agle", "agla",
    "last", "pichle", "pichla", "naale", "ninne", "repu", "ivala", "ivaala", "eeroju", "ninna",
}

HINGLISH = {"kya", "hai", "ka", "ki", "ke", "mera", "meri", "mere", "dikhao", "batao", "ne", "tha", "thi",
            "kal", "aaj", "wala", "wali", "kahan", "mein", "nahi", "bola", "kaha", "kaun", "kab"}
KANNADA_LATIN = {"yenu", "enu", "nanna", "thorisu", "torisu", "ide", "illa", "beku", "naale", "ninne", "nodu",
                 "kodi", "kodu", "yaava", "yavdu", "ella", "swalpa", "maadi", "helu", "bandide", "kalisu",
                 "kalsidde", "irodu", "elli"}
TELUGU_LATIN = {"naa", "enti", "chupinchu", "choopinchu", "undi", "ledu", "kavali", "repu", "ninna", "kada",
                "chudagala", "chudu", "choodu", "chudandi", "okasari", "pampinchanu", "pampinchu", "pampu",
                "pampindi", "edo", "adi", "idi", "nenu", "naaku", "emi", "ekkada", "enduku", "entha", "cheppu",
                "cheppandi", "ivvu", "ivvandi", "gurinchi", "vachindi", "unnayi", "vunna"}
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
    script: str = "Latn"  # how the user wrote: Latn (incl. romanized Indic), Deva, Telu, Taml, …
    # Filled by the structured Gemini parse (understanding_from_parse); defaults describe the rule-based path.
    not_types: list[str] = field(default_factory=list)
    date_precision: str = "exact"  # exact | approximate
    date_refers: str = "either"  # event | saved | either
    names: list[str] = field(default_factory=list)
    ask: str = "show"  # show | fact | list | status
    fact_wanted: str | None = None
    parsed: bool = False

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
    # ऀ-෿ covers Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam
    # (including vowel signs, which \w alone would split on).
    return re.findall(r"[\wऀ-෿]+", (text or "").lower())


# Unicode block → (script code, language when the script alone decides it)
SCRIPTS: list[tuple[str, str, str | None]] = [
    ("ऀ-ॿ", "Deva", None),  # Hindi or Marathi (and others): needs a language check
    ("ঀ-৿", "Beng", "bn-IN"),
    ("਀-੿", "Guru", "pa-IN"),
    ("઀-૿", "Gujr", "gu-IN"),
    ("଀-୿", "Orya", "od-IN"),
    ("஀-௿", "Taml", "ta-IN"),
    ("ఀ-౿", "Telu", "te-IN"),
    ("ಀ-೿", "Knda", "kn-IN"),
    ("ഀ-ൿ", "Mlym", "ml-IN"),
]
MARATHI_DEVA = re.compile(r"आहे|माझ|मला|दाखव|काय|कधी|होतं|केलं|सांग|पाहिजे|आठवड|कोणत|मध्ये|च्या|ची\b|चा\b")


def detect_script(text: str) -> str:
    counts = {code: len(re.findall(f"[{rng}]", text or "")) for rng, code, _ in SCRIPTS}
    best = max(counts, key=counts.get)
    return best if counts[best] else "Latn"


def detect_language(text: str) -> str:
    """Fast offline guess. Typed queries are also checked with Sarvam language ID (see retrieval.understand)."""
    script = detect_script(text)
    for _, code, lang in SCRIPTS:
        if code == script and lang:
            return lang
    if script == "Deva":
        return "mr-IN" if MARATHI_DEVA.search(text) else "hi-IN"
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
    for rules in (TYPE_RULES, GENERIC_RULES):
        for pattern, types in rules:
            if re.search(pattern, t):
                for ty in types:
                    if ty not in out:
                        out.append(ty)
        if out:
            break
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

    # Week / month phrases ("last wk", "a couple of wks back", "2 weeks ago", "this month").
    wk = r"(?:weeks?|wks?|hafte|hafta)"
    if re.search(rf"\b(last|previous|pichle|pichla|pichhle)\s+{wk}\b", t):
        start = today - timedelta(days=today.weekday() + 7)
        return start, start + timedelta(days=6)
    if re.search(rf"\b(this|is)\s+{wk}\b", t):
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    if re.search(rf"\b(next|agle|agla)\s+{wk}\b", t):
        start = today - timedelta(days=today.weekday()) + timedelta(days=7)
        return start, start + timedelta(days=6)
    if re.search(rf"\b(couple|few|kuch)\s+(of\s+)?{wk}\s+(back|ago|pehle)\b", t):
        return today - timedelta(days=28), today - timedelta(days=3)
    m = re.search(rf"\b(\d+|one|two|three|four)\s+{wk}\s+(back|ago|pehle)\b", t)
    if m:
        n = {"one": 1, "two": 2, "three": 3, "four": 4}.get(m.group(1)) or int(m.group(1))
        mid = today - timedelta(days=7 * n)
        return mid - timedelta(days=4), mid + timedelta(days=4)
    if re.search(r"\b(few|couple\s+of|kuch)\s+days?\s+(back|ago|pehle)\b", t):
        return today - timedelta(days=7), today - timedelta(days=1)
    if re.search(r"\b(this|is)\s+month\b", t):
        return today.replace(day=1), today
    if re.search(r"\b(last|previous|pichle)\s+month\b", t):
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end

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
    u.script = detect_script(text)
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


def _parse_iso(v) -> date | None:
    try:
        return date.fromisoformat(v) if isinstance(v, str) else None
    except ValueError:
        return None


def _str_list(v) -> list[str]:
    return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


SUPPORTED_LANGUAGES = ("en-IN", "hi-IN", "bn-IN", "ta-IN", "te-IN", "kn-IN", "ml-IN", "mr-IN", "gu-IN", "pa-IN", "od-IN")


def understanding_from_parse(text: str, parse: dict, language_hint: str | None, script: str) -> Understanding | None:
    """Validate the structured Gemini parse into an Understanding; None if nothing in it is usable."""
    from app.services.doctypes import normalize

    def types(v) -> list[str]:
        out = [normalize(t) for t in _str_list(v)]
        return list(dict.fromkeys(t for t in out if t != "other"))

    if not isinstance(parse, dict):
        return None
    doc_types, not_types = types(parse.get("types")), types(parse.get("not_types"))
    names = list(dict.fromkeys(_str_list(parse.get("names"))))[:6]
    d = parse.get("date") if isinstance(parse.get("date"), dict) else {}
    d_from = _parse_iso(d.get("from"))
    d_to = _parse_iso(d.get("to")) or d_from
    if d_from is None:
        d_to = None
    elif d_to < d_from:
        d_from, d_to = d_to, d_from
    ask = parse.get("ask") if parse.get("ask") in ("show", "fact", "list", "status") else None
    if not (doc_types or names or d_from or ask):
        return None
    hinted = language_hint if language_hint and language_hint != "unknown" else None
    plang = parse.get("language")
    if plang not in SUPPORTED_LANGUAGES:
        plang = None
    fact = parse.get("fact_wanted")
    return Understanding(
        text=text, search_text=text, language=hinted or plang or detect_language(text), script=script,
        doc_types=doc_types, not_types=not_types, date_from=d_from, date_to=d_to,
        date_precision=d.get("precision") if d.get("precision") in ("exact", "approximate") else "exact",
        date_refers=d.get("refers_to") if d.get("refers_to") in ("event", "saved", "either") else "either",
        names=names, entities=list(names), ask=ask or "show",
        fact_wanted=fact if isinstance(fact, str) and fact.strip() and fact != "null" else None,
        unclear=bool(parse.get("unclear")) and not doc_types and not names, parsed=True,
    )
