"""
AI DevOps Incident Copilot — ChromaDB Vector Store.

Manages the ChromaDB persistent client, collection lifecycle,
document insertion, and semantic similarity search.

C5 fix: Thread-safe singleton initialization using threading.Lock
to prevent race conditions during concurrent access.
"""



import logging
import threading
from typing import Dict, List, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from config.settings import get_settings

logger = logging.getLogger("copilot.rag.vector_store")

# C5: Thread-safe singleton using Lock instead of bare globals
_lock = threading.Lock()
_client: Optional[chromadb.ClientAPI] = None
_collection: Optional[chromadb.Collection] = None


def _get_client() -> chromadb.ClientAPI:
    """Get or create the persistent ChromaDB client (thread-safe)."""
    global _client
    if _client is not None:
        return _client
    with _lock:
        # Double-checked locking
        if _client is None:
            settings = get_settings()
            _client = chromadb.Client(
                ChromaSettings(
                    chroma_db_impl="duckdb+parquet",
                    persist_directory=settings.chroma_persist_dir,
                    anonymized_telemetry=False,
                )
            )
            logger.info("ChromaDB client initialized at %s", settings.chroma_persist_dir)
    return _client


def get_vector_store() -> chromadb.Collection:
    """Get or create the runbooks collection (thread-safe)."""
    global _collection
    if _collection is not None:
        return _collection
    with _lock:
        # Double-checked locking
        if _collection is None:
            client = _get_client()
            settings = get_settings()
            _collection = client.get_or_create_collection(
                name=settings.chroma_collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                "ChromaDB collection '%s' ready (%d documents)",
                settings.chroma_collection_name,
                _collection.count(),
            )
    return _collection


def add_documents(
    ids: List[str],
    documents: List[str],
    embeddings: List[List[float]],
    metadatas: Optional[List[Dict]] = None,
) -> int:
    """
    Add documents with pre-computed embeddings to the vector store.

    Returns the number of documents added.
    """
    collection = get_vector_store()
    collection.add(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas or [{}] * len(ids),
    )
    logger.info("Added %d documents to collection", len(ids))
    return len(ids)


def query(
    query_embedding: List[float],
    n_results: int = 5,
    where: Optional[Dict] = None,
) -> Dict:
    """
    Semantic similarity search against the vector store.

    Returns dict with 'ids', 'documents', 'metadatas', 'distances'.
    """
    collection = get_vector_store()
    kwargs = {
        "query_embeddings": [query_embedding],
        "n_results": min(n_results, collection.count()) if collection.count() > 0 else 1,
    }
    if where:
        kwargs["where"] = where

    results = collection.query(**kwargs)
    return results


def reset_collection() -> None:
    """Delete and recreate the collection (used for force re-indexing)."""
    global _collection
    with _lock:
        client = _get_client()
        settings = get_settings()
        try:
            client.delete_collection(settings.chroma_collection_name)
            logger.info("Deleted collection '%s'", settings.chroma_collection_name)
        except Exception:
            pass
        _collection = None
    get_vector_store()


def count() -> int:
    """Return document count in the collection."""
    return get_vector_store().count()
