from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import time
from config import settings


class SimpleRateLimiter:
    def __init__(self, requests: int, window_seconds: int):
        self.requests = requests
        self.window = window_seconds
        self._store = {}

    def is_allowed(self, key: str) -> bool:
        now = time.time()
        entry = self._store.get(key)
        if not entry:
            self._store[key] = (now, 1)
            return True
        window_start, count = entry
        if now - window_start > self.window:
            self._store[key] = (now, 1)
            return True
        if count < self.requests:
            self._store[key] = (window_start, count + 1)
            return True
        return False


rate_limiter = SimpleRateLimiter(settings.RATE_LIMIT_REQUESTS, settings.RATE_LIMIT_WINDOW_SECONDS)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        if not rate_limiter.is_allowed(client_ip):
            return Response(status_code=429, content=b"Too Many Requests")
        return await call_next(request)