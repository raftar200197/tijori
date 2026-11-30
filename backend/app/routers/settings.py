from fastapi import APIRouter
from fastapi import Depends
from app.security import rate_limit

from app.config import get_settings
from app.db import get_db
from app.schemas import SettingsPatch

router = APIRouter(tags=["settings"])
DEFAULTS = {"voice_enabled": True, "show_confidence": True, "preferred_language": None}


async def _load() -> dict:
    doc = await get_db().settings.find_one({"_id": get_settings().demo_user_id}) or {}
    return {k: doc.get(k, v) for k, v in DEFAULTS.items()}


@router.get("/settings", dependencies=[Depends(rate_limit("read"))])
async def get_user_settings():
    return await _load()


@router.patch("/settings", dependencies=[Depends(rate_limit("write"))])
async def patch_settings(body: SettingsPatch):
    changes = body.model_dump(exclude_unset=True)
    if changes:
        await get_db().settings.update_one({"_id": get_settings().demo_user_id}, {"$set": changes}, upsert=True)
    return await _load()
