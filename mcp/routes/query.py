from fastapi import APIRouter, Depends, HTTPException, Request
from schemas import QueryRequest, QueryResponse
from auth import get_current_user
from validation import is_select_only, contains_forbidden_keyword, extract_identifiers, ensure_limit
from db import execute_select, execute_query
from config import settings
import logging
from asyncpg.exceptions import PostgresSyntaxError

router = APIRouter(prefix="", tags=["mcp"])
logger = logging.getLogger("routes.query")

ROLE_POLICIES = {
    "reader": {"max_rows": settings.DEFAULT_ROW_LIMIT, "allowed_tables": None},
    "analyst": {"max_rows": settings.ANALYST_ROW_LIMIT, "allowed_tables": None},
    "admin": {"max_rows": 10000, "allowed_tables": None},
}

# If ALLOWED_TABLES configured globally, use it to restrict reader/analyst
if settings.ALLOWED_TABLES:
    allowed = {t.strip().lower() for t in settings.ALLOWED_TABLES.split(",") if t.strip()}
    ROLE_POLICIES["reader"]["allowed_tables"] = allowed
    ROLE_POLICIES["analyst"]["allowed_tables"] = allowed


@router.post("/mcp/query", response_model=QueryResponse)
async def mcp_query(req: QueryRequest, request: Request, user = Depends(get_current_user)):
    sql = req.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Empty query")
    if len(sql) > 20000:
        raise HTTPException(status_code=400, detail="Query too long")
    if not is_select_only(sql):
        execute_func = execute_query
    else:
        execute_func = execute_select

    forbidden = contains_forbidden_keyword(sql)
    if forbidden:
        raise HTTPException(status_code=400, detail=f"Forbidden keyword detected: {forbidden}")

    ids = extract_identifiers(sql)
    policy = ROLE_POLICIES.get(user.role)
    if not policy:
        raise HTTPException(status_code=403, detail="Role not recognized")
    allowed_tables = policy.get("allowed_tables")
    if allowed_tables is not None:
        for t in ids:
            t_simple = t.split('.')[-1]
            if t_simple not in allowed_tables:
                raise HTTPException(status_code=403, detail=f"Access to table '{t}' is not allowed for role {user.role}")

    max_rows = policy.get("max_rows", settings.DEFAULT_ROW_LIMIT)
    sql_to_run = ensure_limit(sql, max_rows)

    logger.info("User %s executing query role=%s client=%s tables=%s", user.username, user.role, request.client.host if request.client else "unknown", ids)

    try:
        rows = await execute_func(request.app.state.db_pool, sql_to_run, req.params)
        return QueryResponse(rows=rows, rowcount=len(rows), meta={"tables": ids, "sql_executed": sql_to_run})
    except PostgresSyntaxError as pse:
        logger.exception("query execution failed: %s", pse)
        raise HTTPException(status_code=400, detail="Wrong syntax used")
    except Exception as e:
        logger.exception("query execution failed: %s", e)
        raise HTTPException(status_code=500, detail="Database error")