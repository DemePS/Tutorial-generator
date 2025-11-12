"""Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    """Request schema for tutorial generation."""

    technology: str = Field(..., description="Technology name (e.g., 'FastAPI', 'Redis')")
    max_repos: int = Field(default=3, ge=1, le=3, description="Maximum repositories to analyze")


class JobResponse(BaseModel):
    """Job status response schema."""

    job_id: str
    technology: str
    status: str
    progress: int = Field(ge=0, le=100)
    max_repos: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class GenerateResponse(BaseModel):
    """Response schema for generate endpoint."""

    job_id: str
    status: str
    message: str


class TutorialResult(BaseModel):
    """Tutorial result schema."""

    job_id: str
    status: str
    tutorial: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    database: str
    redis: str
    worker: str


