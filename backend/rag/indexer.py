"""
AI DevOps Incident Copilot — Runbook Indexer.

Scans the runbooks directory, chunks markdown documents,
embeds them, and indexes into ChromaDB for semantic retrieval.
"""



import hashlib
import logging
from pathlib import Path
from typing import List, Tuple

from config.settings import get_settings
from rag.embeddings import embed_batch
from rag.vector_store import add_documents, reset_collection, count

logger = logging.getLogger("copilot.rag.indexer")


def _chunk_markdown(content: str, filename: str, max_chunk_size: int = 1000) -> List[Tuple[str, dict]]:
    """
    Split a markdown document into semantic chunks by headers.

    Each chunk retains its section hierarchy and source filename as metadata.
    Falls back to size-based splitting if no headers are found.
    """
    lines = content.split("\n")
    chunks: List[Tuple[str, dict]] = []
    current_chunk_lines: List[str] = []
    current_section = "Introduction"

    for line in lines:
        # Detect markdown headers
        if line.startswith("#"):
            # Flush current chunk
            if current_chunk_lines:
                chunk_text = "\n".join(current_chunk_lines).strip()
                if chunk_text:
                    chunks.append((
                        chunk_text,
                        {"source": filename, "section": current_section},
                    ))
                current_chunk_lines = []

            current_section = line.lstrip("#").strip()

        current_chunk_lines.append(line)

        # Size-based splitting within a section
        combined = "\n".join(current_chunk_lines)
        if len(combined) > max_chunk_size:
            chunk_text = combined.strip()
            if chunk_text:
                chunks.append((
                    chunk_text,
                    {"source": filename, "section": current_section},
                ))
            current_chunk_lines = []

    # Flush remaining
    if current_chunk_lines:
        chunk_text = "\n".join(current_chunk_lines).strip()
        if chunk_text:
            chunks.append((
                chunk_text,
                {"source": filename, "section": current_section},
            ))

    return chunks


def _generate_chunk_id(filename: str, index: int, content: str) -> str:
    """Generate a deterministic ID for a chunk based on content hash."""
    content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
    return f"{filename}_{index}_{content_hash}"


async def index_runbooks(force: bool = False) -> int:
    """
    Index all markdown runbooks from the configured runbooks directory.

    Args:
        force: If True, clear existing index and rebuild.

    Returns:
        Number of document chunks indexed.
    """
    settings = get_settings()
    runbooks_dir = Path(settings.runbooks_dir)

    if not runbooks_dir.exists():
        logger.warning("Runbooks directory does not exist: %s", runbooks_dir)
        runbooks_dir.mkdir(parents=True, exist_ok=True)
        return 0

    # Find all markdown files
    md_files = list(runbooks_dir.glob("*.md"))
    if not md_files:
        logger.info("No markdown files found in %s", runbooks_dir)
        return 0

    if force:
        logger.info("Force re-index: clearing existing collection")
        reset_collection()
    elif count() > 0:
        logger.info("Collection already has %d documents. Skipping. Use force=True to re-index.", count())
        return count()

    # Chunk all documents
    all_chunks: List[Tuple[str, dict]] = []
    for md_file in md_files:
        try:
            content = md_file.read_text(encoding="utf-8")
            chunks = _chunk_markdown(content, md_file.name)
            all_chunks.extend(chunks)
            logger.info("Chunked %s into %d pieces", md_file.name, len(chunks))
        except Exception as exc:
            logger.error("Failed to process %s: %s", md_file.name, exc)

    if not all_chunks:
        return 0

    # Generate IDs and extract texts
    texts = [chunk[0] for chunk in all_chunks]
    metadatas = [chunk[1] for chunk in all_chunks]
    ids = [_generate_chunk_id(m["source"], i, t) for i, (t, m) in enumerate(all_chunks)]

    # Embed all chunks
    logger.info("Embedding %d chunks...", len(texts))
    embeddings = embed_batch(texts)

    # Store in vector database
    added = add_documents(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    logger.info("Successfully indexed %d runbook chunks from %d files", added, len(md_files))
    return added
