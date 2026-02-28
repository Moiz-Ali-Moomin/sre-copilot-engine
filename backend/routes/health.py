"""
AI DevOps Incident Copilot — Health Check Route.
"""



import logging

from fastapi import APIRouter

from config.settings import get_settings
from models.schemas import HealthResponse

logger = logging.getLogger("copilot.routes.health")
router = APIRouter(prefix="/api", tags=["health"])

settings = get_settings()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return service health status."""
    chroma_status = "unknown"
    try:
        from rag.vector_store import get_vector_store
        vs = get_vector_store()
        count = vs.count()
        chroma_status = f"connected ({count} documents)"
    except Exception as exc:
        chroma_status = f"error: {str(exc)[:100]}"

    return HealthResponse(
        status="healthy",
        version="1.0.0",
        openai_configured=bool(settings.openai_api_key and settings.openai_api_key != "sk-your-openai-api-key-here"),
        chroma_status=chroma_status,
    )
