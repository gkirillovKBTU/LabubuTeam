import sqlparse
from typing import List, Optional
import logging

logger = logging.getLogger("validation")

FORBIDDEN_KEYWORDS = {"insert", "update", "delete", "truncate", "alter", "drop", "create", "copy"}


def is_select_only(sql: str) -> bool:
    try:
        parsed = sqlparse.parse(sql)
        if not parsed:
            return False
        for stmt in parsed:
            # find first meaningful token
            first = None
            for tok in stmt.tokens:
                if not tok.is_whitespace and tok.ttype is not sqlparse.tokens.Comment:
                    first = tok
                    break
            if first is None:
                continue
            tval = first.value.lower()
            if not (tval.startswith("select") or tval.startswith("with")):
                return False
        return True
    except Exception:
        logger.exception("is_select_only parsing failed")
        return False


def contains_forbidden_keyword(sql: str) -> Optional[str]:
    lower = sql.lower()
    for kw in FORBIDDEN_KEYWORDS:
        if kw in lower:
            return kw
    return None


def extract_identifiers(sql: str) -> List[str]:
    identifiers: List[str] = []
    try:
        parsed = sqlparse.parse(sql)
        for stmt in parsed:
            tokens = list(stmt.tokens)
            for i, tok in enumerate(tokens):
                val = tok.value.lower()
                if val.strip() in ("from", "join"):
                    j = i + 1
                    while j < len(tokens) and tokens[j].is_whitespace:
                        j += 1
                    if j < len(tokens):
                        next_tok = tokens[j]
                        name = next_tok.value.strip()
                        name = name.split()[0]
                        # name = name.strip(",()\"'`)"")
                        identifiers.append(name.lower())
    except Exception:
        logger.exception("extract_identifiers failed")
    return identifiers


def ensure_limit(sql: str, limit: int) -> str:
    lower = sql.lower()
    if "limit" in lower:
        return sql
    return sql.rstrip().rstrip(";") + f" LIMIT {limit};"