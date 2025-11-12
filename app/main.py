"""FastAPI application main file."""

import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db, init_db
from app.models import Job, JobStatus
from app.redis_client import check_redis_connection
from app.schemas import (
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    JobResponse,
    TutorialResult,
)
from app.tasks import generate_tutorial_task

settings = get_settings()

# Rate limiter
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting Tutorial Generator API")
    try:
        init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Database initialization error: {e}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Tutorial Generator API")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered tutorial generator from GitHub repositories",
    lifespan=lifespan,
)

# Add rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    db_status = "connected"
    redis_status = "connected"
    worker_status = "active"
    
    try:
        # Check database
        from app.database import SessionLocal
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
    except Exception:
        db_status = "disconnected"
    
    # Check Redis
    if not check_redis_connection():
        redis_status = "disconnected"
    
    return HealthResponse(
        status="healthy" if all([
            db_status == "connected",
            redis_status == "connected",
        ]) else "degraded",
        database=db_status,
        redis=redis_status,
        worker=worker_status,
    )


@app.post("/api/v1/generate", response_model=GenerateResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(f"{settings.rate_limit_per_hour}/hour")
async def generate_tutorial(
    request: Request,
    generate_request: GenerateRequest,
    db: Session = Depends(get_db),
):
    """
    Generate a tutorial for a technology.
    
    Args:
        request: FastAPI request object (for rate limiting)
        generate_request: Generation request with technology name
        db: Database session
        
    Returns:
        Job information
    """
    # Check concurrent jobs limit
    active_jobs = db.query(Job).filter(
        Job.status.in_([JobStatus.QUEUED.value, JobStatus.PROCESSING.value])
    ).count()
    
    if active_jobs >= settings.max_concurrent_jobs:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Maximum concurrent jobs ({settings.max_concurrent_jobs}) reached. Please try again later.",
        )
    
    # Create job
    job_id = str(uuid4())
    job = Job(
        id=job_id,
        technology=generate_request.technology,
        status=JobStatus.QUEUED.value,
        progress=0,
        max_repos=generate_request.max_repos,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Start background task
    try:
        generate_tutorial_task.delay(job_id, generate_request.technology, generate_request.max_repos)
        logger.info(f"Started tutorial generation job {job_id} for {generate_request.technology}")
    except Exception as e:
        logger.error(f"Failed to start task: {e}")
        job.status = JobStatus.FAILED.value
        job.error_message = str(e)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start tutorial generation",
        )
    
    return GenerateResponse(
        job_id=job_id,
        status=job.status,
        message="Tutorial generation started",
    )


@app.get("/api/v1/jobs/{job_id}", response_model=JobResponse)
async def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """
    Get job status.
    
    Args:
        job_id: Job identifier
        db: Database session
        
    Returns:
        Job status information
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    
    return JobResponse(**job.to_dict())


@app.get("/api/v1/jobs/{job_id}/result", response_model=TutorialResult)
async def get_job_result(job_id: str, db: Session = Depends(get_db)):
    """
    Get completed tutorial result.
    
    Args:
        job_id: Job identifier
        db: Database session
        
    Returns:
        Tutorial result
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    
    if job.status != JobStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job is not completed. Current status: {job.status}",
        )
    
    return TutorialResult(
        job_id=job.id,
        status=job.status,
        tutorial=job.result.get("tutorial") if job.result else None,
        error_message=job.error_message,
    )


@app.delete("/api/v1/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_job(job_id: str, db: Session = Depends(get_db)):
    """
    Cancel a running job.
    
    Args:
        job_id: Job identifier
        db: Database session
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    
    if job.status in [JobStatus.COMPLETED.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel job with status: {job.status}",
        )
    
    # Revoke Celery task
    from app.celery_app import celery_app
    celery_app.control.revoke(job_id, terminate=True)
    
    job.status = JobStatus.CANCELLED.value
    db.commit()
    
    return None


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=settings.debug,
    )

