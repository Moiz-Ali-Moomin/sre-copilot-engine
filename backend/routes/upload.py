"""
AI DevOps Incident Copilot — File Upload Route.

Handles file upload, parsing, and content extraction for
.log, .txt, .yaml, .yml, and .md files.
"""



import logging
import re
from pathlib import Path, PurePosixPath
from uuid import uuid4

import yaml
from fastapi import APIRouter, HTTPException, UploadFile, File

from config.settings import get_settings
from models.schemas import FileUploadResponse

logger = logging.getLogger("copilot.routes.upload")
router = APIRouter(prefix="/api", tags=["upload"])

settings = get_settings()

ALLOWED_EXTENSIONS = {".log", ".txt", ".yaml", ".yml", ".md"}
MAX_UPLOAD_BYTES = 1 * 1024 * 1024  # 1 MB hard limit
MAX_YAML_ANCHORS = 50  # YAML bomb protection


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)) -> FileUploadResponse:
    """
    Upload a file for incident analysis.

    Accepts .log, .txt, .yaml, .yml, .md files up to 10 MB.
    Parses the file and returns its content for use as context.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # C1: Sanitize filename — strip path components to prevent traversal
    safe_basename = PurePosixPath(file.filename).name
    if not safe_basename or safe_basename.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename")
    if ".." in file.filename or "/" in file.filename or "\\" in file.filename:
        logger.warning("Rejected suspicious filename: %s", file.filename)
        raise HTTPException(status_code=400, detail="Invalid filename — path characters not allowed")

    ext = Path(safe_basename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    # C8: Enforce 1MB upload size limit
    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File too large. Maximum size: 1 MB",
        )

    try:
        content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            content = raw_bytes.decode("latin-1")
        except Exception:
            raise HTTPException(status_code=400, detail="Unable to decode file content")

    # C6: YAML bomb protection — reject excessive anchors before parsing
    if ext in {".yaml", ".yml"}:
        anchor_count = len(re.findall(r"&\w+", content))
        if anchor_count > MAX_YAML_ANCHORS:
            logger.warning("YAML bomb detected: %d anchors in %s", anchor_count, safe_basename)
            raise HTTPException(
                status_code=400,
                detail=f"YAML rejected: excessive anchors ({anchor_count}). Max allowed: {MAX_YAML_ANCHORS}",
            )
        try:
            yaml.safe_load(content)
        except yaml.YAMLError as exc:
            logger.warning("Uploaded YAML has syntax errors: %s", exc)
            content = f"[YAML PARSE WARNING: {exc}]\n\n{content}"

    # C1: Save with UUID-prefixed sanitized filename to isolated uploads dir
    uploads_dir = Path(settings.uploads_dir)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    upload_path = uploads_dir / f"{uuid4().hex}_{safe_basename}"
    upload_path.write_bytes(raw_bytes)

    logger.info("File uploaded: %s (%d bytes)", file.filename, len(raw_bytes))

    return FileUploadResponse(
        filename=file.filename,
        content_type=file.content_type or "text/plain",
        content=content,
        size_bytes=len(raw_bytes),
    )
