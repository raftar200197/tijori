"""Relevance scoring (0–100) and confidence bands.

score = weighted mix of
  semantic  (0.30) — Atlas vector score and/or keyword overlap
  type      (0.45) — only when the query names a document type
  date      (0.25) — only when the query names a date or range
plus up to +10 for named entities found in the item, and −15 for an item
superseded by another candidate of the requested type (boarding pass > ticket).
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from app.services.doctypes import label, type_fit
from app.services.understanding import STOPWORDS, Understanding, tokenize

W_SEM, W_TYPE, W_DATE = 0.30, 0.45, 0.25
HIGH, MEDIUM, GAP = 80, 50, 10


@dataclass
class Scored:
    item: dict
    score: int
    matched_fields: list[str] = field(default_factory=list)
    type_c: float = 0.0
    name_hit: bool = False


def item_haystack(item: dict) -> str:
    parts = [
        label(item.get("doc_type")), item.get("doc_type") or "", item.get("title") or "",
        item.get("summary") or "", " ".join(item.get("tags") or []), item.get("context") or "",
        item.get("source") or "",
    ]
    for f in item.get("fields") or []:
        parts.append(f"{f.get('label', '')} {f.get('key', '')}")
        if not f.get("sensitive"):
            parts.append(str(f.get("value", "")))
    for c in item.get("checklist") or []:
        parts.append(c.get("text", ""))
    parts.extend(item.get("bullets") or [])
    parts.append((item.get("extracted_text") or "")[:3000])  # facts that didn't become fields
    return " ".join(parts)


def _tok_match(q: str, toks: set[str]) -> bool:
    if q in toks:
        return True
    if len(q) >= 4:
        return any(t.startswith(q) or (len(t) >= 4 and q.startswith(t)) for t in toks)
    return False


def lexical_score(query_tokens: list[str], item: dict) -> float:
    if not query_tokens:
        return 0.0
    toks = set(tokenize(item_haystack(item)))
    hits = sum(1 for q in query_tokens if _tok_match(q, toks))
    return hits / len(query_tokens)


def vector_abs(score: float | None) -> float:
    """Atlas cosine vectorSearchScore is (1 + cos) / 2; map the useful band to 0–1."""
    if score is None:
        return 0.0
    return max(0.0, min(1.0, (score - 0.6) / 0.25))


def _local_date(dt, tz) -> date | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt)
        except ValueError:
            return None
    if isinstance(dt, datetime):
        return (dt.astimezone(tz) if dt.tzinfo else dt).date()
    return dt


def _legacy_date_component(item: dict, u: Understanding, tz) -> float:
    d = _local_date(item.get("event_date"), tz)
    if d is None:
        return 0.0  # the query names a date; an undated item can't be shown to match it
    if u.date_from <= d <= u.date_to:
        return 1.0
    gap = min(abs((d - u.date_from).days), abs((d - u.date_to).days))
    return 0.3 if gap <= 1 else 0.0


def saved_in_range(item: dict, u: Understanding, tz) -> bool:
    """'The code I got last week': the date can be when the item was saved, not a date printed on it."""
    d = _local_date(item.get("created_at"), tz)
    return d is not None and u.date_from <= d <= u.date_to


def type_component(item: dict, u: Understanding) -> float:
    dt = item.get("doc_type")
    if not u.doc_types or dt not in u.doc_types:
        return 0.0
    return 1.0 if dt == u.doc_types[0] else 0.85


def _score_rules(items: list[dict], u: Understanding, vec_scores: dict[str, float], tz) -> list[Scored]:
    """Scoring for the rule-based fallback understanding (unchanged behaviour)."""
    q_tokens = tokenize(u.search_text) or tokenize(u.text)
    ents = [e.lower() for e in u.entities]
    # Name-like words only (Latin script, 3+ letters): Indic-script tokens here are mostly function words.
    name_ents = [e for e in ents if re.fullmatch(r"[a-z][a-z0-9'&.-]{2,}", e)]
    sems: dict[str, float] = {}
    for it in items:
        sems[it["id"]] = max(vector_abs(vec_scores.get(it["id"])), lexical_score(q_tokens, it))
    best_sem = max(sems.values(), default=0.0)
    has_type, has_date = bool(u.doc_types), u.date_from is not None
    # No semantic signal at all (e.g. native-script query, no vector index): judge on type/date alone.
    w_sem = W_SEM if best_sem > 0 or not (has_type or has_date) else 0.0
    best_sem = best_sem or 1.0
    weights = w_sem + (W_TYPE if has_type else 0) + (W_DATE if has_date else 0)

    # Names the user said ("Whole Truth", "Ram Hardware") are the strongest signal in a personal vault:
    # a multi-word name found as a phrase, or 2+ distinct name words, outranks a guessed type or a loose date.
    phrases = [e for e in ents if " " in e.strip()]

    def name_strength(it: dict, hay: set[str], text: str) -> bool:
        if any(p in text for p in phrases):
            return True
        return len({e for e in name_ents if _tok_match(e, hay)}) >= 2

    out: list[Scored] = []
    for it in items:
        sem = 0.5 * sems[it["id"]] + 0.5 * (sems[it["id"]] / best_sem)
        hay_text = item_haystack(it).lower()
        hay = set(tokenize(hay_text))
        name_hit = name_strength(it, hay, hay_text)
        date_ok = has_date and (_legacy_date_component(it, u, tz) == 1.0 or saved_in_range(it, u, tz))
        total, weights_i = w_sem * sem, weights
        matched: list[str] = []
        tc = 0.0
        if has_type:
            tc = type_component(it, u)
            if name_hit:
                tc = max(tc, 0.85)  # the named item is what they want, whatever type was guessed
            total += W_TYPE * tc
            if tc:
                matched.append("doc_type")
        if has_date:
            if name_hit and not date_ok:
                weights_i -= W_DATE  # "the code they sent last week": the date is about sending, not the item
            else:
                dc = _legacy_date_component(it, u, tz)
                total += W_DATE * dc
                if dc == 1.0:
                    matched.append("event_date")
        score = 100 * total / weights_i if weights_i else 0
        ent_hits = [e for e in ents if _tok_match(e, hay)]
        score += min(10, 5 * len(ent_hits))
        if has_date and not date_ok and not name_hit:
            score = min(score, 45)  # the query names a date this item doesn't have
        if name_ents and not any(_tok_match(e, hay) for e in name_ents) and not date_ok \
                and vector_abs(vec_scores.get(it["id"])) < 0.5:
            score -= 30  # names something ("geyser", "Swiggy") this item never mentions
        for f in it.get("fields") or []:
            if not f.get("sensitive") and q_tokens and set(tokenize(str(f.get("value", "")))) & set(q_tokens):
                matched.append(f.get("key"))
        sc = Scored(item=it, score=score, matched_fields=matched, type_c=tc)
        sc.name_hit = name_hit
        out.append(sc)

    if any(x.name_hit for x in out):
        for x in out:
            if not x.name_hit:
                x.score -= 25  # another item carries the name the user said

    return _finish(out)


APPROX_DAYS = 7  # "last two weeks" is fuzzy: an item a week either side still fits
W_NAME, NAME_MAX = 5, 10
NAME_MISS_PENALTY, MISS_CAP = 30, 45
KEYWORD_BONUS = 15


def _in_window(d: date, u: Understanding) -> bool:
    slack = timedelta(days=APPROX_DAYS if u.date_precision == "approximate" else 0)
    return u.date_from - slack <= d <= u.date_to + slack


def date_component(item: dict, u: Understanding, tz) -> float | None:
    """1.0 inside the window, 0.0 outside, None when the item has no date the query could mean.
    "either": the item's own date (show, bill, journey) when it has one; the saved date only for undated items.
    Otherwise everything saved recently would match "last week's movie tickets"."""
    event, saved = _local_date(item.get("event_date"), tz), _local_date(item.get("created_at"), tz)
    d = {"event": event, "saved": saved}.get(u.date_refers, event or saved)
    if d is None:
        return None
    return 1.0 if _in_window(d, u) else 0.0


_MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"


def id_tokens(text: str, u: Understanding | None = None) -> list[str]:
    """Query tokens that look like IDs/codes: 4+ chars mixing letters and digits, 6+ digits, or 6+ uppercase
    letters (PNRs). Pieces of a date ("25th", "25nov", "20261125") are not IDs."""
    stamps = set()
    for d in (u.date_from, u.date_to) if u else ():
        if d:
            stamps |= {d.strftime("%Y%m%d"), d.strftime("%d%m%Y"), d.strftime("%d%m%y")}
    out = []
    for t in re.findall(r"[A-Za-z0-9]+", text or ""):
        low = t.lower()
        if re.fullmatch(r"\d{1,2}(st|nd|rd|th)|\d{1,4}" + _MONTHS + r"|" + _MONTHS + r"\d{1,4}", low) or low in stamps:
            continue
        has_d, has_a = any(c.isdigit() for c in t), any(c.isalpha() for c in t)
        if (has_d and has_a and len(t) >= 4) or (t.isdigit() and len(t) >= 6) or (len(t) >= 6 and t.isupper()):
            out.append(low)
    return out


_WORD = r"[\wऀ-෿]"  # same letters as tokenize(), so a phrase can't start or end inside a word


def _name_word(w: str, hay: set[str]) -> bool:
    """One name word in the item: exact, or an inflection of it ("plumb" ~ "plumbing", "plumbers" ~ "plumber").
    A shorter item word only counts when it differs by a plural/possessive ending: "link" is not "LinkedIn"."""
    if w in hay:
        return True
    if len(w) < 4:
        return False
    return any(t.startswith(w) or (len(t) >= 4 and w.startswith(t) and len(w) - len(t) <= 2) for t in hay)


def _name_hit(name: str, hay: set[str], hay_text: str) -> bool:
    """A name is found when its phrase is in the item text as whole words, or all its content words are
    (not 'the', 1-letter). Whole words only: "ENE" is not inside "generated", "UC" not inside "product"."""
    n = name.strip().lower()
    if not n:
        return False
    if re.search(f"(?<!{_WORD}){re.escape(n)}(?!{_WORD})", hay_text):
        return True
    toks = tokenize(n)
    words = [t for t in toks if len(t) > 1 and t not in STOPWORDS] or toks
    return bool(words) and all(_name_word(w, hay) for w in words)


def _score_parsed(items: list[dict], u: Understanding, vec_scores: dict[str, float], tz) -> list[Scored]:
    raw = u.search_text or u.text
    q_tokens = tokenize(raw)
    names = [n.lower() for n in u.names]
    ids = id_tokens(raw, u)
    has_type, has_date = bool(u.doc_types), u.date_from is not None
    kept = []
    for it in items:
        tf = type_fit(it.get("doc_type"), u.doc_types, u.not_types)
        if tf is not None:  # None: the user ruled this kind out
            kept.append((it, tf))
    sems = {it["id"]: max(vector_abs(vec_scores.get(it["id"])), lexical_score(q_tokens, it)) for it, _ in kept}
    best_sem = max(sems.values(), default=0.0)
    w_sem = W_SEM if best_sem > 0 or not (has_type or has_date or names) else 0.0
    best_sem = best_sem or 1.0

    hays: dict[str, set[str]] = {}
    hits_by: dict[str, list[str]] = {}
    for it, _ in kept:
        hay_text = item_haystack(it)
        hays[it["id"]] = hay = set(tokenize(hay_text))
        hits_by[it["id"]] = [n for n in names if _name_hit(n, hay, hay_text.lower())]
    # When some item literally carries a name the user said, a look-alike can't borrow it from a date or from
    # meaning; those excuses are for names no item spells the same way (native-script brand vs English item).
    name_seen = any(hits_by.values())
    # The type guess was right when an item of the asked kind carries the name; then another kind of item that
    # merely mentions it (a website linking to LinkedIn, for "LinkedIn job posts") isn't lifted to the asked type.
    typed_hit = any(hits_by[it["id"]] and tf >= 0.9 for it, tf in kept)

    out: list[Scored] = []
    for it, tf in kept:
        hits, hay = hits_by[it["id"]], hays[it["id"]]
        if hits and has_type and not typed_hit and vector_abs(vec_scores.get(it["id"])) >= 0.5:
            # The named item is what they want, whatever type was guessed, when the meaning search agrees; an item
            # that only mentions the word ("bike" in a bike insurance, for "bike RC") keeps its own type fit.
            tf = max(tf, 0.85)
        dc = date_component(it, u, tz) if has_date else None
        sem = 0.5 * sems[it["id"]] + 0.5 * (sems[it["id"]] / best_sem)
        total, weights = w_sem * sem, w_sem
        matched: list[str] = []
        if has_type:
            total, weights = total + W_TYPE * tf, weights + W_TYPE
            if tf:
                matched.append("doc_type")
        if dc is not None:  # an item with no relevant date is neutral: the date weight is dropped
            total, weights = total + W_DATE * dc, weights + W_DATE
            if dc == 1.0:
                matched.append("event_date")
        score = 100 * total / weights if weights else 0
        score += min(NAME_MAX, W_NAME * len(hits))
        if ids:  # before the caps below, so a capped item stays capped
            score += min(KEYWORD_BONUS, KEYWORD_BONUS * sum(1 for t in ids if t in hay))
        vouched = not name_seen and (dc == 1.0 or vector_abs(vec_scores.get(it["id"])) >= 0.5)
        if names and not hits and not vouched:
            # Names something this item never mentions, and neither a date nor the meaning search vouches for it
            # (a native-script brand vs an English item would), or another item has the name: a different thing.
            score = min(score - NAME_MISS_PENALTY, MISS_CAP)
        if dc == 0.0 and not hits:
            score = min(score, MISS_CAP)  # the query names a date this item clearly doesn't have
        for f in it.get("fields") or []:
            if not f.get("sensitive") and q_tokens and set(tokenize(str(f.get("value", "")))) & set(q_tokens):
                matched.append(f.get("key"))
        out.append(Scored(item=it, score=score, matched_fields=matched, type_c=tf, name_hit=bool(hits)))
    return _finish(out)


def score_items(items: list[dict], u: Understanding, vec_scores: dict[str, float], tz) -> list[Scored]:
    return _score_parsed(items, u, vec_scores, tz) if u.parsed else _score_rules(items, u, vec_scores, tz)


def _finish(out: list[Scored]) -> list[Scored]:
    by_id = {s.item["id"]: s for s in out}
    for s in out:
        sup = s.item.get("superseded_by")
        if sup and sup in by_id and by_id[sup].type_c >= s.type_c and by_id[sup].type_c > 0:
            s.score -= 15
    for s in out:
        s.score = int(round(max(0, min(100, s.score))))
    # Highest score first; ties in chronological order (Saturday before Sunday).
    out.sort(key=lambda s: (-s.score, _sort_date(s.item.get("event_date"))))
    return out


def _sort_date(dt) -> float:
    if isinstance(dt, datetime):
        return dt.timestamp()
    return float("inf")


def pick_band(scored: list[Scored]) -> tuple[str, list[Scored]]:
    if not scored or scored[0].score < MEDIUM:
        return "low", []
    top = scored[0]
    second = scored[1].score if len(scored) > 1 else 0
    if top.score >= HIGH and top.score - second >= GAP:
        return "high", [top]
    floor = max(MEDIUM, top.score - 15)  # only genuine alternatives, not every partial match
    return "medium", [s for s in scored[:3] if s.score >= floor] or [top]
