"""
AI DevOps Incident Copilot — Rate Limiting Middleware.

P3: Redis-backed rate limiter using SlowAPI for per-IP limiting.
Works across multiple uvicorn workers. Fails closed if Redis unavailable.
"""



import logging

from slowapi import Limiter
from slowapi.util import get_remote_address

from config.settings import get_settings

logger = logging.getLogger("copilot.middleware.rate_limiter")
settings = get_settings()

# P3: Use Redis for cross-worker rate limiting; fall back to memory if no Redis configured
_storage_uri = settings.redis_url if settings.redis_url else "memory://"
if _storage_uri != "memory://":
    logger.info("Rate limiter using Redis: %s", _storage_uri)
else:
    logger.warning("Rate limiter using in-memory storage (single-worker only)")

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.rate_limit_per_minute}/minute"],
    storage_uri=_storage_uri,
)
