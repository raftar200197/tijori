"""Recognition keyterms from the user's own vault (brands, places, names) to bias speech-to-text."""

import logging
import re

log = logging.getLogger(__name__)

KEYTERM_FIELDS = {"company", "brand", "store", "theatre", "movie", "person", "insurer", "airline",
                  "network", "platform", "shared_by", "route"}
MAX_LEN = 64


def keyterms_from_items(items: list[dict], limit: int = 50) -> list[str]:
    """Distinct non-sensitive values and capitalised title words, most recent items first."""
    out: list[str] = []
    seen: set[str] = set()

    def add(v) -> None:
        if not isinstance(v, str):
            return
        # Sarvam rejects a keyterm containing "," or ";": "PVR: Nexus, Koramangala" -> two terms.
        for part in re.split(r"[,;]", v):
            part = part.strip()
            if part and len(part) <= MAX_LEN and part.lower() not in seen:
                seen.add(part.lower())
                out.append(part)

    for it in items:
        for f in it.get("fields") or []:
            if f.get("sensitive") or f.get("key") not in KEYTERM_FIELDS:
                continue
            add(f.get("value"))
        words = (it.get("title") or "").split()
        for w in words[1:]:
            w = w.strip(".,:;!?()\"'")
            if len(w) > 1 and w[0].isupper() and w.isalpha():
                add(w)
        if len(out) >= limit:
            break
    return out[:limit]


async def vault_keyterms(db, user_id: str) -> list[str]:
    """Never raises: a failing lookup just means no keyterms."""
    try:
        cur = (db.items.find({"user_id": user_id, "status": "ready"}, {"fields": 1, "title": 1})
               .sort("created_at", -1).limit(200))
        return keyterms_from_items([i async for i in cur])
    except Exception:
        log.exception("vault_keyterms failed")
        return []
