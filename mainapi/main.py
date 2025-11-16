import os
from fastapi import FastAPI
import logging
import uvicorn

from src.routes import auth as auth_router
from src.routes import convert as convert_router
from src.helpers.middleware import RateLimitMiddleware
from src.db.models import metadata
from fastapi.middleware.cors import CORSMiddleware
# from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import create_engine
from config import settings, setup_logging


app = FastAPI(title=settings.APP_NAME, version="0.1.0")

# logging


# app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(convert_router.router)


@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    # detect environment
    production = settings.ENVIRONMENT.lower() == "prod"
    port = int(os.getenv("PORT", "8787"))
    host = os.getenv("HOST", "0.0.0.0" if production else "127.0.0.1")
    workers = settings.WORKERS
    log_level = "info" if production else "debug"

    reload_enabled = not production
    if reload_enabled and workers > 1:
        workers = 1

    DATABASE_URL = settings.DATABASE_URL
    logging.warning(DATABASE_URL)
    engine = create_engine(DATABASE_URL, echo=True)
    metadata.create_all(bind=engine)

    setup_logging(settings.LOG_CONFIG_PATH, settings.LOG_DIR_PATH)
    logger = logging.getLogger("nl2sql")
    logger.info("Launching application (production=%s) on %s:%s with workers=%s reload=%s", production, host, port, workers, reload_enabled)

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload_enabled,
        log_level=log_level,
        workers=workers,
    )