"""
AI DevOps Incident Copilot — Chat Route.

Handles both streaming (SSE) and synchronous chat endpoints.
"""



import json
import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from config.settings import get_settings
from middleware.rate_limiter import limiter
from models.schemas import ChatRequest, ChatResponse, StreamChunk

logger = logging.getLogger("copilot.routes.chat")
router = APIRouter(prefix="/api", tags=["chat"])

settings = get_settings()


@router.post("/chat")
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def chat_stream(request: Request, body: ChatRequest):
    """
    Streaming chat endpoint using Server-Sent Events (SSE).

    Runs the incident agent and streams tool status updates and tokens
    in real-time, finishing with the structured analysis JSON.
    """
    if not settings.openai_api_key or settings.openai_api_key == "sk-your-openai-api-key-here":
        raise HTTPException(status_code=503, detail="OpenAI API key not configured")

    session_id = body.session_id or str(uuid4())

    async def event_generator():
        try:
            from agents.incident_agent import run_incident_agent_stream

            async for chunk in run_incident_agent_stream(
                message=body.message,
                session_id=session_id,
                file_content=body.file_content,
                file_name=body.file_name,
            ):
                # P4: Stop streaming if client disconnected
                if await request.is_disconnected():
                    logger.info("Client disconnected mid-stream, session=%s", session_id)
                    break
                yield {
                    "event": chunk.type,
                    "data": json.dumps(chunk.model_dump(), default=str),
                }

        except Exception as exc:
            logger.exception("Agent streaming error")
            if not await request.is_disconnected():
                error_chunk = StreamChunk(type="error", content=f"Analysis error: {str(exc)}")
                yield {
                    "event": "error",
                    "data": json.dumps(error_chunk.model_dump(), default=str),
                }

    return EventSourceResponse(event_generator())


@router.post("/chat/sync", response_model=ChatResponse)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def chat_sync(request: Request, body: ChatRequest) -> ChatResponse:
    """
    Synchronous (non-streaming) chat endpoint.

    Runs the full agent pipeline and returns the complete analysis.
    """
    if not settings.openai_api_key or settings.openai_api_key == "sk-your-openai-api-key-here":
        raise HTTPException(status_code=503, detail="OpenAI API key not configured")

    session_id = body.session_id or str(uuid4())

    try:
        from agents.incident_agent import run_incident_agent

        analysis = await run_incident_agent(
            message=body.message,
            session_id=session_id,
            file_content=body.file_content,
            file_name=body.file_name,
        )

        return ChatResponse(
            session_id=session_id,
            analysis=analysis,
        )

    except Exception as exc:
        logger.exception("Agent execution error")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(exc)}")
