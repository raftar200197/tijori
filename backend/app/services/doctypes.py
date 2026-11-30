"""Document types the extractor may assign, with human labels."""

DOC_TYPES: dict[str, str] = {
    "movie_ticket": "movie ticket",
    "flight_ticket": "flight ticket",
    "boarding_pass": "boarding pass",
    "train_ticket": "train ticket",
    "train_search": "train search results",
    "bus_ticket": "bus ticket",
    "event_ticket": "event ticket",
    "pan_card": "PAN card",
    "aadhaar_card": "Aadhaar card",
    "id_card": "ID card",
    "vehicle_rc": "RC (registration certificate)",
    "resume": "resume",
    "job_posting": "job post",
    "grocery_list": "grocery list",
    "shopping_list": "shopping list",
    "whiteboard": "whiteboard notes",
    "meeting_notes": "meeting notes",
    "wifi": "WiFi details",
    "credentials": "login details",
    "bill": "bill",
    "invoice": "invoice",
    "tax_challan": "tax challan",
    "receipt": "receipt",
    "prescription": "prescription",
    "medical_report": "medical report",
    "insurance": "insurance document",
    "warranty": "warranty card",
    "invitation": "invitation",
    "recipe": "recipe",
    "note": "note",
    "website": "website",
    "offer": "offer",
    "link": "link",
    "other": "item",
}


# Types Gemini sometimes invents, mapped onto ours.
ALIASES: dict[str, str] = {
    "tax_invoice": "invoice", "sales_invoice": "invoice", "gst_invoice": "invoice",
    "tax_receipt": "tax_challan", "challan": "tax_challan", "income_tax_challan": "tax_challan",
    "insurance_policy": "insurance", "vehicle_insurance": "insurance",
    "job_post": "job_posting", "job_opening": "job_posting", "job": "job_posting",
    "train_schedule": "train_search", "train_search_results": "train_search",
    "cv": "resume", "biodata": "resume", "portfolio": "website", "personal_website": "website",
    "notes": "note", "book_notes": "note",
    "coupon": "offer", "promotion": "offer", "promo": "offer", "discount": "offer", "sale": "offer",
}


def normalize(doc_type: str | None) -> str:
    dt = (doc_type or "other").strip().lower().replace(" ", "_").replace("-", "_")
    dt = ALIASES.get(dt, dt)
    return dt if dt in DOC_TYPES else "other"


def label(doc_type: str | None) -> str:
    return DOC_TYPES.get(doc_type or "other", (doc_type or "item").replace("_", " "))


# Names for the same document: users say "bill", "invoice" and "receipt" interchangeably ("my plumber bill" is
# a tax invoice), so these fit almost as well as the asked type itself.
_SAME: list[set[str]] = [
    {"invoice", "bill", "receipt"},
]
SAME: dict[str, set[str]] = {t: g for g in _SAME for t in g}
# Types that are the same kind of thing but a different document (symmetric groups).
_GROUPS: list[set[str]] = [
    {"boarding_pass", "flight_ticket"},
    {"resume", "website"},
    {"note", "whiteboard", "meeting_notes"},
    {"offer"},
]
RELATED: dict[str, set[str]] = {t: g for g in _GROUPS for t in g}
# Catch-all types: could be anything, so neither a match nor a clear mismatch.
NEUTRAL = {"other", "note", "link"}


def type_fit(item_type: str | None, asked: list[str], excluded: list[str]) -> float | None:
    """None = excluded; 1.0 asked; 0.9 another name for it; 0.6 related kind; 0.5 neutral catch-all; 0.0 other."""
    t = item_type or "other"
    if t in excluded:
        return None
    if t in asked:
        return 1.0
    if any(t in SAME.get(a, ()) for a in asked):
        return 0.9
    if any(t in RELATED.get(a, ()) for a in asked):
        return 0.6
    return 0.5 if t in NEUTRAL else 0.0
