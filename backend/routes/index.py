"""
AI DevOps Incident Copilot — Runbook Indexing Route.

Triggers re-indexing of markdown runbooks into ChromaDB.
"""



import logging

from fastapi import APIRouter, HTTPException

from models.schemas import IndexRequest, IndexResponse
from rag.indexer import index_runbooks

logger = logging.getLogger("copilot.routes.index")
router = APIRouter(prefix="/api", tags=["indexing"])


@router.post("/index", response_model=IndexResponse)
async def reindex_runbooks(request: IndexRequest = IndexRequest()) -> IndexResponse:
    """
    Re-index all runbooks from the /runbooks directory into ChromaDB.

    Set `force=true` to clear the existing index and rebuild from scratch.
    """
    try:
        count = await index_runbooks(force=request.force)
        return IndexResponse(
            status="success",
            documents_indexed=count,
            message=f"Successfully indexed {count} runbook chunks",
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.exception("Runbook indexing failed")
        raise HTTPException(status_code=500, detail=f"Indexing failed: {str(exc)}")
