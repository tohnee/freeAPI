import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.database import engine, Base
from app.config import get_settings
from app.middleware.rate_limit_dep import init_rate_limiter
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    redis_conn = None
    try:
        from redis.asyncio import Redis
        redis_conn = Redis.from_url(settings.redis_url, decode_responses=False)
        await redis_conn.ping()
        logger.info("Connected to Redis for rate limiting")
    except Exception:
        logger.warning("Redis unavailable, using in-memory rate limiting")
        redis_conn = None
    init_rate_limiter(redis_conn)
    app.state.redis = redis_conn
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Auto-seed free providers from env vars
    try:
        from scripts.seed_providers import seed_providers
        await seed_providers()
    except Exception:
        logger.info("No free provider API keys configured — skipping seed")
    yield
    if redis_conn:
        await redis_conn.close()
    await engine.dispose()


app = FastAPI(
    title="FreeAPI",
    description="Free LLM API Aggregation Platform",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)


@app.get("/health")
async def health():
    return {"status": "ok"}


# Register routers
from app.api.auth.routes import router as auth_router
from app.api.v1.chat import router as chat_router
from app.api.v1.models import router as models_router
from app.api.v1.embeddings import router as embeddings_router
from app.api.v1.usage import router as usage_router

app.include_router(auth_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(models_router, prefix="/api")
app.include_router(embeddings_router, prefix="/api")
app.include_router(usage_router, prefix="/api")

# Serve static frontend (landing page, playground)
import os
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui():
    html_path = os.path.join(frontend_path, "swagger.html")
    with open(html_path) as f:
        return HTMLResponse(f.read())


@app.get("/openapi.json", include_in_schema=False)
async def openapi():
    return app.openapi()


app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
