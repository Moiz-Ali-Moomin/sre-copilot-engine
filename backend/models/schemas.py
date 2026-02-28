"""
AI DevOps Incident Copilot — Pydantic Schemas.

Defines request/response models for all API endpoints.
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ── Enums ───────────────────────────────────────────────────────────────

class SeverityLevel(str, Enum):
    """Incident severity classification."""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


# ── Chat ────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Incoming chat request from the frontend."""
    message: str = Field(..., min_length=1, max_length=10000, description="User's incident query")
    session_id: Optional[str] = Field(default=None, description="Chat session identifier")
    file_content: Optional[str] = Field(default=None, description="Content of uploaded file(s)")
    file_name: Optional[str] = Field(default=None, description="Name of uploaded file")


class IncidentAnalysis(BaseModel):
    """Structured incident analysis returned by the agent."""
    root_cause: str = Field(..., description="Identified root cause of the incident")
    severity: SeverityLevel = Field(..., description="Severity classification")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence in the analysis (0-1)")
    explanation: str = Field(..., description="Detailed explanation of the diagnosis")
    remediation_steps: List[str] = Field(..., description="Ordered steps to remediate the incident")
    suggested_slack_message: str = Field(..., description="Draft Slack incident message")


class ChatResponse(BaseModel):
    """Full chat response including analysis and metadata."""
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    analysis: IncidentAnalysis
    raw_response: Optional[str] = Field(default=None, description="Raw LLM output for debugging")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class StreamChunk(BaseModel):
    """Individual chunk in a streaming response."""
    type: str = Field(..., description="Chunk type: 'token', 'tool_start', 'tool_end', 'final', 'error'")
    content: str = Field(default="", description="Chunk content")
    tool_name: Optional[str] = Field(default=None, description="Tool name if type is tool_start/tool_end")
    analysis: Optional[IncidentAnalysis] = Field(default=None, description="Final analysis if type is 'final'")


# ── File Upload ─────────────────────────────────────────────────────────

class FileUploadResponse(BaseModel):
    """Response after file upload and parsing."""
    filename: str
    content_type: str
    content: str
    size_bytes: int
    message: str = "File uploaded and parsed successfully"


# ── Health ──────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """Health check endpoint response."""
    status: str = "healthy"
    version: str = "1.0.0"
    openai_configured: bool = False
    chroma_status: str = "unknown"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── Indexing ────────────────────────────────────────────────────────────

class IndexRequest(BaseModel):
    """Request to re-index runbooks."""
    force: bool = Field(default=False, description="Force re-index even if already indexed")


class IndexResponse(BaseModel):
    """Response after runbook indexing."""
    status: str
    documents_indexed: int
    message: str
