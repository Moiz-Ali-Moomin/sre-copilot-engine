"""
AI DevOps Incident Copilot — OpenAI Embeddings.

Wraps the OpenAI embeddings API for both single and batch embedding.
"""



import logging
from typing import List

from openai import OpenAI

from config.settings import get_settings

logger = logging.getLogger("copilot.rag.embeddings")

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    """Lazy-init OpenAI client."""
    global _client
    if _client is None:
        settings = get_settings()
        _client = OpenAI(api_key=settings.openai_api_key)
    return _client


def embed_text(text: str) -> List[float]:
    """
    Generate an embedding vector for a single text string.

    Uses the model configured in OPENAI_EMBEDDING_MODEL.
    """
    settings = get_settings()
    client = _get_client()
    response = client.embeddings.create(
        input=text,
        model=settings.openai_embedding_model,
    )
    return response.data[0].embedding


def embed_batch(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    """
    Generate embeddings for a batch of texts.

    Splits into sub-batches of `batch_size` to respect API limits.
    """
    settings = get_settings()
    client = _get_client()
    all_embeddings: List[List[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        response = client.embeddings.create(
            input=batch,
            model=settings.openai_embedding_model,
        )
        batch_embeddings = [item.embedding for item in response.data]
        all_embeddings.extend(batch_embeddings)
        logger.debug("Embedded batch %d-%d of %d", i, i + len(batch), len(texts))

    return all_embeddings
