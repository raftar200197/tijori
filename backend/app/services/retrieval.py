"""POST /query: understand → search → score → band → answer → save turn."""

import asyncio
import logging
import time
from datetime import date, datetime

from pymongo.errors import PyMongoError

from app.ai import gemini
from app.config import get_settings
from app.services import answers
from app.services.items import new_id, scoring_view, serialize, utcnow
from app.services.scoring import Scored, pick_band, score_items
from app.services.understanding import Understanding, tokenize, understand_rules

log = logging.getLogger(__name__)
MAX_ITEMS_SCANNED = 500
_query_form: str | None = None  # which $vectorSearch query shape this cluster accepts
_vector_off_until = 0.0


async def understand(text: str, language_hint: str | None) -> Understanding:
    now = datetime.now(get_settings().tz)
    u = understand_rules(text, now, language_hint)
    mode = get_settings().gemini_query_understanding
    if u.unclear or not gemini.available() or mode == "never":
        return u
    # Rules read English/Hinglish keywords. A query in another script ("రెండు వారాల క్రితం …"), or one where the
    # rules found no document type, goes to Gemini, which handles every Indian language and code-mixing.
    if mode == "auto" and u.doc_types and u.script == "Latn":
        return u
    try:
        g = await gemini.understand_query(text, now, language_hint)
    except gemini.GeminiUnavailable as e:
        log.info("Gemini understanding unavailable, using rules: %s", e)
        return u
    if g.get("unclear") and not u.doc_types:
        u.unclear = True
        return u
    if not (language_hint and language_hint != "unknown") and g.get("language"):
        u.language = g["language"]
    u.search_text = g.get("search_text") or u.search_text
    g_types = [t for t in g.get("doc_types") or [] if isinstance(t, str)]
    u.doc_types = list(dict.fromkeys([*u.doc_types, *g_types])) if u.doc_types else g_types
    if u.date_from is None:  # rules resolve dates exactly; Gemini fills the rest
        try:
            if g.get("date_from"):
                u.date_from = date.fromisoformat(g["date_from"])
                u.date_to = date.fromisoformat(g.get("date_to") or g["date_from"])
        except ValueError:
            pass
    u.entities = list(dict.fromkeys([*u.entities, *[str(e).lower() for e in g.get("entities") or []]]))[:6]
    return u


async def vector_scores(db, user_id: str, query: str) -> dict[str, float]:
    """Best Atlas vectorSearchScore per item; {} if vector search is unavailable."""
    global _query_form, _vector_off_until
    s = get_settings()
    if not s.vector_search_enabled or not query or time.monotonic() < _vector_off_until:
        return {}
    forms = [_query_form] if _query_form else ["string", "object"]
    for form in forms:
        stage = {
            "index": s.vector_index_name, "path": "text",
            "query": query if form == "string" else {"text": query},
            "numCandidates": 100, "limit": 20,
            "filter": {"user_id": user_id, "status": "ready"},
        }
        try:
            out: dict[str, float] = {}
            cursor = await db.item_chunks.aggregate([
                {"$vectorSearch": stage},
                {"$project": {"item_id": 1, "score": {"$meta": "vectorSearchScore"}}},
            ])
            async for row in cursor:
                out[row["item_id"]] = max(out.get(row["item_id"], 0.0), row["score"])
            _query_form = form
            return out
        except PyMongoError as e:
            log.info("$vectorSearch (%s form) failed: %s", form, str(e)[:200])
    _vector_off_until = time.monotonic() + 60  # unavailable or rate-limited: keyword search for a minute
    return {}


async def low_reason(db, user_id: str, u: Understanding) -> str:
    if u.unclear:
        return "unclear_speech"
    if u.doc_types:
        has_type = await db.items.count_documents(
            {"user_id": user_id, "status": "ready", "doc_type": {"$in": u.doc_types}}, limit=1)
        if not has_type:
            processing = await db.items.count_documents({"user_id": user_id, "status": "processing"}, limit=1)
            return "still_processing" if processing else "no_items_of_type"
        return "no_match"
    processing = await db.items.count_documents({"user_id": user_id, "status": "processing"}, limit=1)
    return "still_processing" if processing else "no_match"


async def make_answer(text: str, u: Understanding, band: str, results: list[dict], reason: str | None,
                      candidates: list[dict] | None = None) -> tuple[str, str, list[int] | None]:
    """Returns (answer, speakable, relevant). `relevant` = indices into `candidates` that Gemini judged to truly
    match the request (None when Gemini wasn't used)."""
    tz = get_settings().tz
    asked = u.doc_types[0] if u.doc_types else None
    draft = answers.template_answer(band, u.language, results, reason, asked, tz, query=text)
    answer, relevant = draft, None
    cands = candidates if candidates is not None else results
    if get_settings().answer_with_llm and gemini.available():
        try:
            g = await gemini.compose_answer(query=text, language=u.language, band=band, reason=reason,
                                            items=cands, draft=draft, script=u.script)
            cand = answers.limit_words(str(g.get("answer_text") or "").strip())
            if cand and answers.safe_speakable(cand, cands):
                answer = cand
                rel = g.get("relevant")
                if isinstance(rel, list) and cands:
                    relevant = [i for i in rel if isinstance(i, int) and 0 <= i < len(cands)]
        except gemini.GeminiUnavailable as e:
            log.warning("Gemini answer unavailable, using template: %s", str(e)[:200])
    speak = answers.safe_speakable(answer, cands) or answers.safe_speakable(draft, cands)
    if not speak and cands:
        speak = answers.T["high_sensitive"][answers.lang_key(u.language)].format(x=cands[0].get("title"))
    return answer, speak, relevant


def result_payload(scored: list[Scored]) -> list[dict]:
    return [{"item": serialize(s.item), "score": s.score, "matched_fields": s.matched_fields} for s in scored]


async def run_query(db, user_id: str, text: str, language: str | None, session_id: str | None,
                    input_mode: str = "text") -> dict:
    # Typed text: ask Sarvam which language and script it is (romanized Telugu, Marathi vs Hindi …), in
    # parallel with the search; only the answer needs it. Voice already carries the STT language.
    from app.ai import sarvam

    from app.services.understanding import detect_language, detect_script, tokenize as _tok

    hinted = bool(language and language != "unknown")
    script = detect_script(text)
    # Script alone decides Tamil, Telugu, Bengali …; Devanagari needs Hindi vs Marathi; Latin needs a check only
    # when it isn't plainly short English (LID mislabels 2-4 English words, e.g. "ReliabilityBench paper").
    need_lid = not hinted and text.strip() and (
        script == "Deva" or (script == "Latn" and (detect_language(text) != "en-IN" or len(_tok(text)) >= 5)))
    lid = asyncio.create_task(sarvam.identify_language(text)) if need_lid else None
    u = await understand(text, language)
    scored: list[Scored] = []
    if not u.unclear:
        items = [scoring_view(i) async for i in db.items.find({"user_id": user_id, "status": "ready"})
                 .sort("created_at", -1).limit(MAX_ITEMS_SCANNED)]
        vec = await vector_scores(db, user_id, u.search_text or text)
        scored = score_items(items, u, vec, get_settings().tz)
    if lid is not None:
        found = await lid
        if found and found[0]:
            u.language, u.script = found[0], found[1] or u.script
    band, shown = pick_band(scored)
    if band == "low" and u.doc_types and scored:
        # No item of the asked type, but the fact may live inside another document
        # ("my PAN number" → the tax challan's `pan` field).
        q_toks = set(tokenize(text))
        holders = [it for it in items if q_toks & {f.get("key") for f in it.get("fields") or []}
                   and it.get("doc_type") not in u.doc_types]
        if holders and not await db.items.count_documents(
                {"user_id": user_id, "status": "ready", "doc_type": {"$in": u.doc_types}}, limit=1):
            keys = sorted(q_toks & {f.get("key") for it in holders for f in it.get("fields") or []})
            u2 = Understanding(text=u.text, language=u.language, search_text=" ".join(keys), entities=keys)
            band, shown = pick_band(score_items(holders, u2, {}, get_settings().tz))
    reason = await low_reason(db, user_id, u) if band == "low" else None
    # Gemini checks the candidates it is about to describe: up to 3 close ones, so it can narrow a
    # "which one?" to the item actually named, or reject a look-alike ("geyser bill" vs a shower invoice).
    cands = shown
    if band != "low":
        top = scored[0].score
        cands = [x for x in scored[:3] if x.score >= max(50, top - 30)] if band == "medium" else shown
    answer_text, speakable, relevant = await make_answer(text, u, band, [x.item for x in shown], reason,
                                                         [x.item for x in cands])
    if relevant is not None and band != "low":
        if not relevant:
            band, shown, reason = "low", [], "no_match"
        else:
            shown = [cands[i] for i in relevant]
            band = "high" if len(shown) == 1 else "medium"

    query_id = new_id("qry")
    now = utcnow()
    turn = {
        "query_id": query_id, "text": text, "language": u.language, "input_mode": input_mode, "band": band,
        "normalized_query": u.to_dict(), "answer_text": answer_text, "speakable_text": speakable,
        "reason": reason, "candidates": [{"item_id": s.item["id"], "score": s.score} for s in scored[:10]],
        "shown": [s.item["id"] for s in shown], "rejected": [], "actions": [], "created_at": now,
    }
    session = await db.sessions.find_one({"_id": session_id, "user_id": user_id}) if session_id else None
    if session:
        await db.sessions.update_one({"_id": session_id}, {"$push": {"turns": turn}, "$set": {"updated_at": now}})
    else:
        session_id = new_id("ses")
        await db.sessions.insert_one({"_id": session_id, "user_id": user_id, "started_at": now, "updated_at": now,
                                      "first_query": text, "turns": [turn]})
    return {
        "query_id": query_id, "session_id": session_id, "band": band, "language": u.language,
        "normalized_query": u.to_dict(), "results": result_payload(shown),
        "answer_text": answer_text, "speakable_text": speakable, "reason": reason,
    }


async def next_result(db, user_id: str, query_id: str, rejected_item_id: str | None) -> dict | None:
    session = await db.sessions.find_one({"user_id": user_id, "turns.query_id": query_id})
    if not session:
        return None
    turn = next(t for t in session["turns"] if t["query_id"] == query_id)
    rejected = set(turn.get("rejected") or [])
    if rejected_item_id:
        rejected.add(rejected_item_id)
    await db.sessions.update_one(
        {"_id": session["_id"]},
        {"$set": {"turns.$[t].rejected": list(rejected)},
         "$push": {"turns.$[t].actions": {"item_id": rejected_item_id, "action": "rejected", "at": utcnow()}}}
        if rejected_item_id else {"$set": {"turns.$[t].rejected": list(rejected)}},
        array_filters=[{"t.query_id": query_id}],
    )
    remaining = [c for c in turn["candidates"] if c["item_id"] not in rejected]
    tz = get_settings().tz
    base = {"query_id": query_id, "session_id": session["_id"], "language": turn["language"],
            "normalized_query": turn.get("normalized_query")}
    for c in remaining:
        item = await db.items.find_one({"_id": c["item_id"], "user_id": user_id, "status": "ready"})
        if not item:
            continue
        view = scoring_view(item)
        answer = answers.next_answer(turn["language"], view, tz)
        speak = answers.safe_speakable(answer, [view]) or answers.T["high_sensitive"][
            answers.lang_key(turn["language"])].format(x=view.get("title"))
        band = "high" if c["score"] >= 80 else "medium" if c["score"] >= 50 else "low"
        return {**base, "band": band, "results": [{"item": serialize(item), "score": c["score"],
                                                    "matched_fields": []}],
                "answer_text": answer, "speakable_text": speak, "reason": None}
    lk = answers.lang_key(turn["language"])
    msg = answers.T["no_match"][lk]
    return {**base, "band": "low", "results": [], "answer_text": msg, "speakable_text": msg, "reason": "no_match"}


async def record_action(db, user_id: str, query_id: str, item_id: str, action: str) -> bool:
    res = await db.sessions.update_one(
        {"user_id": user_id, "turns.query_id": query_id},
        {"$push": {"turns.$[t].actions": {"item_id": item_id, "action": action, "at": utcnow()}}},
        array_filters=[{"t.query_id": query_id}],
    )
    return res.matched_count > 0
