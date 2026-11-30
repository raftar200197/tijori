from fastapi import APIRouter, HTTPException, Response
from fastapi import Depends
from app.security import rate_limit

from app.config import get_settings
from app.db import get_db
from app.schemas import FeedbackRequest, NextRequest, QueryRequest
from app.services import retrieval

router = APIRouter(tags=["retrieve"])


@router.post("/query", dependencies=[Depends(rate_limit("query"))])
async def query(body: QueryRequest):
    return await retrieval.run_query(get_db(), get_settings().demo_user_id, body.text, body.language,
                                     body.session_id, body.input_mode)


@router.post("/query/{query_id}/next", dependencies=[Depends(rate_limit("query"))])
async def next_match(query_id: str, body: NextRequest):
    out = await retrieval.next_result(get_db(), get_settings().demo_user_id, query_id, body.rejected_item_id)
    if out is None:
        raise HTTPException(404, {"error": "query_not_found"})
    return out


@router.post("/query/{query_id}/feedback", status_code=204, dependencies=[Depends(rate_limit("write"))])
async def feedback(query_id: str, body: FeedbackRequest):
    ok = await retrieval.record_action(get_db(), get_settings().demo_user_id, query_id, body.item_id, body.action)
    if not ok:
        raise HTTPException(404, {"error": "query_not_found"})
    return Response(status_code=204)
