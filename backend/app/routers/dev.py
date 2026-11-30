from fastapi import APIRouter, Depends

from app.ai import gemini
from app.config import get_settings
from app.db import get_db
from app.schemas import SeedRequest
from app.security import require_admin
from app.seed import seed
from app.storage import R2Storage, get_storage

router = APIRouter(tags=["demo"], dependencies=[Depends(require_admin)])


@router.post("/dev/seed")
async def seed_demo(body: SeedRequest):
    ids = await seed(get_db(), get_settings().demo_user_id, reset=body.reset, process_with_ai=body.process_with_ai)
    return {"created": len(ids), "item_ids": ids, "processing": body.process_with_ai}


@router.post("/dev/run-jobs")
async def run_jobs(limit: int = 5):
    """Process queued items now. Serverless deploys process on save and on status polls;
    this is a manual/cron safety net for anything left behind."""
    from app.services.worker import run_pending

    return {"processed": await run_pending(get_db(), max(1, min(limit, 20)))}


@router.get("/dev/status")
async def status():
    """Which integrations are configured — handy while setting up keys."""
    s = get_settings()
    db = get_db()
    vector = "disabled"
    if s.vector_search_enabled:
        try:
            idx = [i async for i in await db.item_chunks.list_search_indexes(s.vector_index_name)]
            vector = idx[0].get("status", "unknown") if idx else "missing"
        except Exception as e:
            vector = f"error: {e}"[:200]
    return {
        "mongodb": "ok" if await db.command("ping") else "error",
        "vector_index": vector,
        "storage": "r2" if isinstance(get_storage(), R2Storage) else "local",
        "worker": "inline (serverless)" if s.inline_worker else ("loop" if s.worker_enabled else "off"),
        "gemini": "configured" if gemini.available() else "missing",
        "sarvam": "configured" if s.sarvam_api_key else "missing",
        "items": await db.items.count_documents({"user_id": s.demo_user_id}),
        "pending_jobs": await db.jobs.count_documents({"state": {"$in": ["pending", "running"]}}),
    }
