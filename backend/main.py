"""
AI DevOps Incident Copilot — FastAPI Application Entry Point.

Production-ready server with structured logging, CORS, rate limiting,
health checks, and automatic runbook indexing on startup.
"""



import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from config.settings import get_settings
from middleware.logging_middleware import LoggingMiddleware
from middleware.auth import APIKeyAuthMiddleware
from middleware.rate_limiter import limiter
from routes import chat_router, health_router, index_router, upload_router


# ── Logging Setup ───────────────────────────────────────────────────────

def _configure_logging() -> None:
    """Configure structured JSON logging for the application."""
    from pythonjsonlogger import jsonlogger

    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    formatter = jsonlogger.JsonFormatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        rename_fields={"asctime": "timestamp", "levelname": "level", "name": "logger"},
    )
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

    # Suppress noisy third-party loggers
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


_configure_logging()
logger = logging.getLogger("copilot")


# ── Lifespan ────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    settings = get_settings()
    logger.info("Starting AI DevOps Incident Copilot v1.0.0")
    logger.info("OpenAI model: %s", settings.openai_model)
    logger.info("ChromaDB dir: %s", settings.chroma_persist_dir)

    # Create required directories
    Path(settings.uploads_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.chroma_persist_dir).mkdir(parents=True, exist_ok=True)

    # Auto-index runbooks on startup
    runbooks_dir = Path(settings.runbooks_dir)
    if runbooks_dir.exists() and list(runbooks_dir.glob("*.md")):
        try:
            if settings.openai_api_key and settings.openai_api_key != "sk-your-openai-api-key-here":
                from rag.indexer import index_runbooks
                count = await index_runbooks(force=False)
                logger.info("Runbook indexing complete: %d chunks", count)
            else:
                logger.warning("OpenAI API key not configured — skipping runbook indexing")
        except Exception as exc:
            logger.error("Runbook auto-indexing failed: %s", exc)
    else:
        logger.info("No runbooks found in %s — skipping indexing", runbooks_dir)

    logger.info("✅ Server ready")
    yield
    logger.info("Shutting down AI DevOps Incident Copilot")


# ── App Creation ────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="AI DevOps Incident Copilot",
        description="RAG-based multi-agent AI system for diagnosing Kubernetes and infrastructure incidents",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Rate limiter
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Logging middleware
    app.add_middleware(LoggingMiddleware)

    # C7: API key authentication
    app.add_middleware(APIKeyAuthMiddleware)

    # Routers
    app.include_router(health_router)
    app.include_router(chat_router)
    app.include_router(upload_router)
    app.include_router(index_router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
