from typing import Any, Dict, List, Optional
import logging

import httpx

logger = logging.getLogger(__name__)


class MCPError(Exception):
    """Base exception for MCP client errors."""


class MCPConnectionError(MCPError):
    """Raised when the client can't reach the MCP server."""


class MCPAuthError(MCPError):
    """Raised when authentication fails or token is missing."""


class MCPQueryError(MCPError):
    """Raised for query execution errors returned by the server."""


class MCPClient:
    """Async client for MCP server.

    Args:
        base_url: base URL of the MCP server (e.g. "http://localhost:8000").
        timeout: request timeout in seconds.
    """

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
        self._token: Optional[str] = None

    async def connect(self) -> None:
        """Create an AsyncClient and optionally probe the health endpoint.

        This method is idempotent.
        """
        if self._client is not None:
            return
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self._timeout)
        # Optional quick health probe; don't raise on probe failure, but log it.
        try:
            r = await self._client.get("/health")
            if r.status_code == 200:
                logger.info("Connected to MCP at %s (health ok)", self.base_url)
            else:
                logger.warning("Connected to MCP at %s but health returned %s", self.base_url, r.status_code)
        except httpx.HTTPError as e:
            # Keep the client but bubble up a connection error when operations run.
            logger.debug("Health probe to MCP failed: %s", e)

    async def close(self) -> None:
        """Close the underlying HTTP client if open."""
        if self._client is not None:
            try:
                await self._client.aclose()
            finally:
                self._client = None

    async def authorize(self, username: str, password: str, token_path: str = "/mcp/token") -> str:
        """Authenticate against the MCP auth endpoint and store the bearer token.

        The method expects a token response JSON containing an `access_token` field
        (compatible with FastAPI OAuth2 / token endpoint shape).

        Raises:
            MCPConnectionError: when network issues prevent contacting the server.
            MCPAuthError: when authentication fails or no token is returned.
        """
        if self._client is None:
            raise MCPConnectionError("Client is not connected; call connect() first")

        try:
            resp = await self._client.post(token_path, data={"username": username, "password": password})
        except httpx.HTTPError as e:
            logger.exception("Failed to contact auth endpoint %s: %s", token_path, e)
            raise MCPConnectionError(str(e)) from e

        if resp.status_code != 200:
            logger.warning("Auth failed for user %s: status=%s body=%s", username, resp.status_code, resp.text)
            raise MCPAuthError(f"Authentication failed: {resp.status_code}")

        try:
            data = resp.json()
        except Exception as e:
            logger.exception("Invalid JSON from auth endpoint: %s", e)
            raise MCPAuthError("Invalid token response") from e

        token = data.get("access_token") or data.get("token")
        if not token:
            logger.error("Token not found in auth response: %s", data)
            raise MCPAuthError("Token missing in auth response")

        self._token = token
        # set Authorization header for subsequent requests
        self._client.headers.update({"Authorization": f"Bearer {self._token}"})
        logger.info("Authenticated as %s", username)
        return self._token

    async def raw_query(self, sql: str, token: str, params: Optional[List[Any]] = None) -> Dict[str, Any]:
        """Execute a raw SELECT query on the MCP server and return parsed JSON.

        The method calls POST /mcp/query with body {"sql": ..., "params": [...]}
        and returns the dict response (expected to conform to QueryResponse).

        Raises:
            MCPConnectionError: on transport/network error.
            MCPAuthError: when authorization is missing or rejected.
            MCPQueryError: when the server returns a 4xx/5xx error for the query.
        """
        if self._client is None:
            raise MCPConnectionError("Client is not connected; call connect() first")

        if not sql or not sql.strip():
            raise ValueError("SQL must be a non-empty string")

        payload: Dict[str, Any] = {"sql": sql}
        if params is not None:
            payload["params"] = params

        if "Authorization" not in self._client.headers:
            self._client.headers.update({"Authorization": f"Bearer {token}"})

        try:
            resp = await self._client.post("/mcp/query", json=payload)
        except httpx.HTTPError as e:
            logger.exception("Failed to POST /mcp/query: %s", e)
            raise MCPConnectionError(str(e)) from e

        # Handle auth errors explicitly
        if resp.status_code == 401:
            logger.warning("Unauthorized when executing query: %s", resp.text)
            raise MCPAuthError("Unauthorized")

        if resp.status_code >= 400:
            # Try to extract a concise error detail, but avoid leaking internals
            detail = None
            try:
                body = resp.json()
                detail = body.get("detail") if isinstance(body, dict) else None
            except Exception:
                detail = resp.text[:200]
            logger.error("Query failed status=%s detail=%s", resp.status_code, detail)
            raise MCPQueryError(f"Query failed: {resp.status_code}")

        try:
            data = resp.json()
        except Exception as e:
            logger.exception("Failed parsing JSON response from /mcp/query: %s", e)
            raise MCPQueryError("Invalid JSON response") from e

        return data

__all__ = ["MCPClient", "MCPError", "MCPConnectionError", "MCPAuthError", "MCPQueryError"]
