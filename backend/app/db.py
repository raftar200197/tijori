import asyncio
import logging

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure
from pymongo.operations import SearchIndexModel

from app.config import get_settings

log = logging.getLogger(__name__)

_client: AsyncMongoClient | None = None
_client_loop = None


def get_db() -> AsyncDatabase:
    """Async client bound to the running event loop. Serverless runtimes may hand each
    invocation a new loop, so a client from an old loop is replaced, not reused."""
    global _client, _client_loop
    s = get_settings()
    if not s.mongodb_uri:
        raise RuntimeError("MONGODB_URI is not set. See backend/.env.example.")
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if _client is None or (loop is not None and loop is not _client_loop):
        _client = AsyncMongoClient(s.mongodb_uri, tz_aware=True, serverSelectionTimeoutMS=8000)
        _client_loop = loop
    return _client[s.mongodb_db]


async def close_db() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None


def vector_index_definition() -> dict:
    s = get_settings()
    return {
        "fields": [
            {"type": "autoEmbed", "modality": "text", "path": "text", "model": s.embedding_model},
            {"type": "filter", "path": "user_id"},
            {"type": "filter", "path": "status"},
            {"type": "filter", "path": "doc_type"},
        ]
    }


async def init_indexes() -> None:
    db = get_db()
    await db.items.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await db.items.create_index([("user_id", ASCENDING), ("doc_type", ASCENDING), ("status", ASCENDING)])
    await db.item_chunks.create_index([("item_id", ASCENDING)])
    await db.jobs.create_index([("state", ASCENDING), ("created_at", ASCENDING)])
    await db.jobs.create_index([("item_id", ASCENDING)])
    await db.sessions.create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
    await db.sessions.create_index([("turns.query_id", ASCENDING)])
    await db.rate_limits.create_index("expires_at", expireAfterSeconds=0)
    await ensure_vector_index()


async def ensure_vector_index() -> None:
    s = get_settings()
    if not s.vector_search_enabled:
        return
    db = get_db()
    try:
        existing = [ix async for ix in await db.item_chunks.list_search_indexes(s.vector_index_name)]
        if existing:
            return
        # The collection must exist before a search index can be created.
        if "item_chunks" not in await db.list_collection_names():
            await db.create_collection("item_chunks")
        await db.item_chunks.create_search_index(
            SearchIndexModel(definition=vector_index_definition(), name=s.vector_index_name, type="vectorSearch")
        )
        log.info("Created vector search index %s", s.vector_index_name)
    except OperationFailure as e:
        log.warning("Could not create vector search index (keyword search will be used): %s", e)
