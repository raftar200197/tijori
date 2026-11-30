"""Document types the extractor may assign, with human labels."""

DOC_TYPES: dict[str, str] = {
    "movie_ticket": "movie ticket",
    "flight_ticket": "flight ticket",
    "boarding_pass": "boarding pass",
    "train_ticket": "train ticket",
    "bus_ticket": "bus ticket",
    "event_ticket": "event ticket",
    "pan_card": "PAN card",
    "aadhaar_card": "Aadhaar card",
    "id_card": "ID card",
    "resume": "resume",
    "job_posting": "job post",
    "grocery_list": "grocery list",
    "shopping_list": "shopping list",
    "whiteboard": "whiteboard notes",
    "meeting_notes": "meeting notes",
    "wifi": "WiFi details",
    "credentials": "login details",
    "bill": "bill",
    "receipt": "receipt",
    "prescription": "prescription",
    "medical_report": "medical report",
    "insurance": "insurance document",
    "warranty": "warranty card",
    "invitation": "invitation",
    "recipe": "recipe",
    "note": "note",
    "link": "link",
    "other": "item",
}


def label(doc_type: str | None) -> str:
    return DOC_TYPES.get(doc_type or "other", (doc_type or "item").replace("_", " "))
