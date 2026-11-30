from fastapi import APIRouter, HTTPException
from fastapi import Depends
from app.security import rate_limit

from app.config import get_settings
from app.db import get_db
from app.services.items import new_id, utcnow

router = APIRouter(tags=["history"])


def _iso(dt):
    return dt.isoformat() if dt else None


@router.get("/sessions", dependencies=[Depends(rate_limit("read"))])
async def list_sessions(cursor: str | None = None, limit: int = 20):
    from datetime import datetime

    q: dict = {"user_id": get_settings().demo_user_id, "turns.0": {"$exists": True}}
    if cursor:
        q["updated_at"] = {"$lt": datetime.fromisoformat(cursor)}
    limit = max(1, min(limit, 100))
    pipeline = [
        {"$match": q}, {"$sort": {"updated_at": -1}}, {"$limit": limit + 1},
        {"$project": {"started_at": 1, "updated_at": 1, "first_query": 1, "turn_count": {"$size": "$turns"}}},
    ]
    rows = [r async for r in await get_db().sessions.aggregate(pipeline)]
    nxt = _iso(rows[limit - 1]["updated_at"]) if len(rows) > limit else None
    return {
        "sessions": [{"id": r["_id"], "started_at": _iso(r["started_at"]), "updated_at": _iso(r["updated_at"]),
                      "first_query": r.get("first_query"), "turn_count": r["turn_count"]} for r in rows[:limit]],
        "next_cursor": nxt,
    }


@router.post("/sessions", status_code=201, dependencies=[Depends(rate_limit("write"))])
async def create_session():
    now = utcnow()
    sid = new_id("ses")
    await get_db().sessions.insert_one({"_id": sid, "user_id": get_settings().demo_user_id, "started_at": now,
                                        "updated_at": now, "first_query": None, "turns": []})
    return {"id": sid, "started_at": _iso(now)}


@router.get("/sessions/{session_id}", dependencies=[Depends(rate_limit("read"))])
async def get_session(session_id: str):
    db = get_db()
    s = await db.sessions.find_one({"_id": session_id, "user_id": get_settings().demo_user_id})
    if not s:
        raise HTTPException(404, {"error": "not_found"})
    ids = {c["item_id"] for t in s["turns"] for c in t.get("candidates", [])}
    titles = {i["_id"]: i.get("title") async for i in db.items.find({"_id": {"$in": list(ids)}}, {"title": 1})}
    turns = []
    for t in s["turns"]:
        shown = set(t.get("shown") or [])
        turns.append({
            "query_id": t["query_id"], "text": t["text"], "language": t.get("language"), "band": t["band"],
            "answer_text": t.get("answer_text"), "reason": t.get("reason"),
            "results": [{"item_id": c["item_id"], "title": titles.get(c["item_id"], "(deleted)"), "score": c["score"]}
                        for c in t.get("candidates", []) if c["item_id"] in shown],
            "actions": [{**a, "at": _iso(a.get("at"))} for a in t.get("actions", [])],
            "created_at": _iso(t.get("created_at")),
        })
    return {"id": s["_id"], "started_at": _iso(s["started_at"]), "turns": turns}
