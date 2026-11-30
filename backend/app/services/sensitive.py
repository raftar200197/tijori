"""Detect sensitive values so they are never spoken aloud."""

import re

PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR_RE = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
SENSITIVE_KEY_RE = re.compile(
    r"pass(word|code|phrase)?|pwd|\bpin\b|otp|cvv|\bpan\b|pan_?(number|no)|aadhaa?r|account_?(number|no)|card_?(number|no)|secret|ssn",
    re.I,
)


def is_sensitive_field(key: str, label: str, value: str) -> bool:
    if SENSITIVE_KEY_RE.search(key or "") or SENSITIVE_KEY_RE.search(label or ""):
        return True
    v = str(value or "")
    return bool(PAN_RE.search(v.upper()) or AADHAAR_RE.search(v))


def mask(value: str) -> str:
    v = str(value or "")
    if len(v) <= 4:
        return "•" * len(v)
    return "•" * (len(v) - 4) + v[-4:]


def secret_values(items: list[dict]) -> list[str]:
    out: list[str] = []
    for it in items:
        for f in it.get("fields") or []:
            if f.get("sensitive") and f.get("value"):
                out.append(str(f["value"]))
    return out


def contains_secret(text: str, secrets: list[str]) -> bool:
    t = (text or "").lower().replace(" ", "")
    if PAN_RE.search((text or "").upper()) or AADHAAR_RE.search(text or ""):
        return True
    return any(s and s.lower().replace(" ", "") in t for s in secrets if len(s) >= 3)
