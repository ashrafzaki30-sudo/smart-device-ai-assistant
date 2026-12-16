"""Bearer token authentication middleware for REST API and MCP endpoints."""

from __future__ import annotations

import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import settings

PUBLIC_PATHS = {
    "/",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/connector-manifest",
}


class BearerAuthMiddleware(BaseHTTPMiddleware):
    """Enforce Authorization: Bearer <API_AUTH_TOKEN> on protected paths when configured."""

    async def dispatch(self, request: Request, call_next):
        if not settings.api_auth_token:
            return await call_next(request)

        path = request.url.path
        if request.method == "OPTIONS" or path in PUBLIC_PATHS or path.startswith("/.well-known"):
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"error": "unauthorized", "detail": "Missing or invalid Bearer token."},
                headers={"WWW-Authenticate": "Bearer"},
            )

        provided = auth_header[len("Bearer ") :].strip()
        if not secrets.compare_digest(provided, settings.api_auth_token):
            return JSONResponse(
                status_code=401,
                content={"error": "unauthorized", "detail": "Invalid Bearer token."},
                headers={"WWW-Authenticate": "Bearer"},
            )

        return await call_next(request)
