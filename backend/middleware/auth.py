"""
AI DevOps Incident Copilot — API Key Authentication Middleware.

C7 fix: Simple API key authentication using X-API-Key header.
Protects all /api/* endpoints except /api/health.
"""



import logging

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from config.settings import get_settings

logger = logging.getLogger("copilot.middleware.auth")

# Endpoints that don't require authentication
PUBLIC_PATHS = {"/api/health", "/docs", "/openapi.json", "/redoc"}


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """Validates X-API-Key header on protected endpoints."""

    async def dispatch(self, request: Request, call_next) -> Response:
        settings = get_settings()

        # Skip auth if no API key is configured (dev mode)
        if not settings.api_key:
            return await call_next(request)

        # Skip auth for public paths
        path = request.url.path.rstrip("/")
        if path in PUBLIC_PATHS or not path.startswith("/api"):
            return await call_next(request)

        # Validate API key
        provided_key = request.headers.get("X-API-Key", "")
        if provided_key != settings.api_key:
            logger.warning(
                "Unauthorized request to %s from %s",
                path,
                request.client.host if request.client else "unknown",
            )
            raise HTTPException(status_code=403, detail="Invalid or missing API key")

        return await call_next(request)
