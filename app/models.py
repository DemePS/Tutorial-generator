"""Database models."""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.database import Base


class JobStatus(str, Enum):
    """Job status enumeration."""

    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(Base):
    """Job model for tutorial generation tasks."""

    __tablename__ = "jobs"

    id = Column(String, primary_key=True, index=True)
    technology = Column(String, nullable=False, index=True)
    status = Column(String, default=JobStatus.QUEUED.value, index=True)
    progress = Column(Integer, default=0)
    max_repos = Column(Integer, default=3)
    
    # Results
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> dict:
        """Convert job to dictionary."""
        return {
            "job_id": self.id,
            "technology": self.technology,
            "status": self.status,
            "progress": self.progress,
            "max_repos": self.max_repos,
            "result": self.result,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


