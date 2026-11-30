import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import close_db, init_indexes
from app.routers import dev, items, query, sessions, settings, voice
from app.services.worker import worker_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("tijori")

_indexes_ready = False


async def ensure_indexes() -> None:
    """Once per process. Runs at startup, and lazily on the first request where the
    platform does not run startup hooks (serverless). Index creation is idempotent,
    so a rare concurrent double run is harmless."""
    global _indexes_ready
    if _indexes_ready or not get_settings().mongodb_uri:
        return
    _indexes_ready = True
    try:
        await init_indexes()
    except Exception:
        log.exception("Index setup failed")


async def seed_if_empty() -> None:
    from app.db import get_db
    from app.seed import seed

    s = get_settings()
    db = get_db()
    try:
        if await db.items.count_documents({"user_id": s.demo_user_id}, limit=1) == 0:
            ids = await seed(db, s.demo_user_id, reset=False)
            log.info("Seeded %d demo items", len(ids))
    except Exception:
        log.exception("Demo seeding failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    task = None
    if s.mongodb_uri:
        await ensure_indexes()
        if s.seed_on_startup:
            await seed_if_empty()
        if s.worker_enabled and not s.inline_worker:
            task = asyncio.create_task(worker_loop())
    else:
        log.warning("MONGODB_URI is not set: only /api/health will work. See backend/.env.example.")
    yield
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    await close_db()


app = FastAPI(title="Tijori API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _lazy_init(request: Request, call_next):
    if request.url.path != "/api/health":
        await ensure_indexes()
    return await call_next(request)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.exception_handler(404)
async def _not_found(request: Request, exc):
    from fastapi.responses import JSONResponse

    detail = getattr(exc, "detail", None)
    if detail and detail != "Not Found":  # our own 404s (e.g. item not found)
        return JSONResponse({"detail": detail}, status_code=404)
    return JSONResponse({"detail": "Not Found", "path": request.url.path,
                         "root_path": request.scope.get("root_path", "")}, status_code=404)


for r in (items, voice, query, sessions, settings, dev):
    app.include_router(r.router, prefix="/api")
