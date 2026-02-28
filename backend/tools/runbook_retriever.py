"""
AI DevOps Incident Copilot — Runbook Retriever Tool.

Performs semantic search over indexed runbooks via ChromaDB.
"""



import logging
from typing import Any, Dict, List

from langchain_core.tools import tool

logger = logging.getLogger("copilot.tools.runbook_retriever")


@tool
def retrieve_runbooks(query: str, top_k: int = 5) -> Dict[str, Any]:
    """
    Search the indexed runbook knowledge base for relevant
    remediation procedures and diagnostic guides.

    Use this tool when you need to find standard operating procedures,
    troubleshooting steps, or best practices for a Kubernetes or
    infrastructure incident.

    Args:
        query: Natural language description of the issue to search for.
        top_k: Number of most relevant runbook chunks to return.

    Returns:
        List of relevant runbook chunks with similarity scores and metadata.
    """
    from rag.embeddings import embed_text
    from rag.vector_store import query as vs_query, count

    doc_count = count()
    if doc_count == 0:
        return {
            "results": [],
            "total_indexed": 0,
            "message": "No runbooks indexed. Please index runbooks first via POST /api/index.",
        }

    # Embed the query
    query_embedding = embed_text(query)

    # Search
    results = vs_query(
        query_embedding=query_embedding,
        n_results=min(top_k, doc_count),
    )

    # Format results with P6 similarity threshold
    SIMILARITY_THRESHOLD = 0.3  # P6: reject results below this threshold (cosine distance > 0.7)
    formatted_results: List[Dict[str, Any]] = []
    if results and results.get("documents"):
        documents = results["documents"][0] if results["documents"] else []
        metadatas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(documents)
        distances = results["distances"][0] if results.get("distances") else [0.0] * len(documents)

        for doc, meta, dist in zip(documents, metadatas, distances):
            similarity = round(1 - dist, 4)  # Convert distance to similarity
            if similarity < SIMILARITY_THRESHOLD:
                logger.warning(
                    "P6: Rejecting low-relevance result (similarity=%.4f < %.2f) from %s",
                    similarity, SIMILARITY_THRESHOLD, meta.get("source", "unknown"),
                )
                continue
            formatted_results.append({
                "content": doc,
                "source": meta.get("source", "unknown"),
                "section": meta.get("section", "unknown"),
                "similarity_score": similarity,
            })

    if not formatted_results and doc_count > 0:
        logger.warning("P6: No runbook results passed similarity threshold (%.2f). Continuing without RAG context.", SIMILARITY_THRESHOLD)

    return {
        "results": formatted_results,
        "total_indexed": doc_count,
        "query": query,
        "message": f"Found {len(formatted_results)} relevant runbook chunks from {doc_count} indexed documents.",
    }
