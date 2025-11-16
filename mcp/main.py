from fastapi import FastAPI
import os
from contextlib import asynccontextmanager
import logging
from config import settings
from routes import query as query_router
from routes import auth as auth_router
from db import connect_db, close_db
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MCP SERVER")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: connect and close DB with logging."""
    logger.info("Starting %s", settings.APP_NAME)
    app.state.db_pool = await connect_db()
    try:
        yield
    finally:
        logger.info("Shutting down %s", settings.APP_NAME)
        await close_db(app.state.db_pool)


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router.router)
app.include_router(query_router.router)


@app.get("/health")
async def health():
    return {"status": "ok"}\

if __name__ == "__main__":
    # detect environment
    production = settings.ENVIRONMENT.lower() == "prod"
    port = int(os.getenv("PORT", "8989"))
    host = os.getenv("HOST", "0.0.0.0" if production else "127.0.0.1")
    workers = settings.WORKERS
    log_level = "info" if production else "debug"

    reload_enabled = not production
    if reload_enabled and workers > 1:
        workers = 1

    logger.info("Launching application (production=%s) on %s:%s with workers=%s reload=%s", production, host, port, workers, reload_enabled)

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload_enabled,
        log_level=log_level,
        workers=workers,
    )
