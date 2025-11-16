import logging
logger = logging.getLogger("nl2sql")


# small helper for text checks
FORBIDDEN_WORDS = {"drop", "delete", "truncate", "alter", "insert"}


def contains_forbidden(text: str) -> bool:
    lower = text.lower()
    return any(w in lower for w in FORBIDDEN_WORDS)