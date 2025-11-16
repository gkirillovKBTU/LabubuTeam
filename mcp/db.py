import asyncpg
import logging
from typing import List, Any, Dict
from config import settings

logger = logging.getLogger("db")


async def connect_db():
    pool = await asyncpg.create_pool(dsn=settings.DATABASE_URL, min_size=1, max_size=10)
    logger.info("DB pool created")
    return pool


async def close_db(pool: asyncpg.pool.Pool):
    if pool:
        await pool.close()
        pool = None
        logger.info("DB pool closed")


async def execute_select(pool, sql: str, params: List[Any] | None = None) -> List[Dict[str, Any]]:
    async with pool.acquire() as conn:
        # set statement timeout in milliseconds
        await conn.execute(f"SET statement_timeout = {int(settings.QUERY_TIMEOUT_SECONDS * 1000)}")
        if params:
            records = await conn.fetch(sql, *params)
        else:
            records = await conn.fetch(sql)
        return [dict(r) for r in records]


async def execute_query(pool, sql: str, params: List[Any] | None = None) -> List[Dict[str, Any]]:
    async with pool.acquire() as conn:
        await conn.execute(f"SET statement_timeout = {int(settings.QUERY_TIMEOUT_SECONDS * 1000)}")
        if params:
            status = await conn.execute(sql, *params)
        else:
            status = await conn.execute(sql)
        return status
