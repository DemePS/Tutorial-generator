"""Celery tasks for tutorial generation."""

from datetime import datetime
from uuid import uuid4

from loguru import logger
from sqlalchemy.orm import Session

from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Job, JobStatus
from app.agents.graph import tutorial_graph
from app.agents.state import AgentState


@celery_app.task(bind=True, name="generate_tutorial")
def generate_tutorial_task(self, job_id: str, technology: str, max_repos: int = 3):
    """
    Generate tutorial task.
    
    Args:
        job_id: Job identifier
        technology: Technology name
        max_repos: Maximum repositories to analyze
    """
    db: Session = SessionLocal()
    
    try:
        # Update job status
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            logger.error(f"Job {job_id} not found")
            return
        
        job.status = JobStatus.PROCESSING.value
        job.progress = 0
        db.commit()
        
        # Initialize state
        initial_state: AgentState = {
            "technology": technology,
            "max_repos": max_repos,
            "repositories": [],
            "analyzed_repos": [],
            "patterns": [],
            "best_practices": [],
            "architecture": {},
            "tutorial_structure": {},
            "tutorial_content": {},
            "quality_score": 0.0,
            "errors": [],
            "progress": 0,
            "current_step": "start",
            "messages": [],  # Initialize messages list for LangGraph
        }
        
        # Run the graph
        logger.info(f"Starting tutorial generation for {technology}")
        
        # Update progress periodically during execution
        def update_progress(state: dict):
            """Update job progress in database."""
            try:
                job.progress = state.get("progress", 0)
                db.commit()
            except Exception as e:
                logger.warning(f"Failed to update progress: {e}")
        
        # Run graph (in production, you might want to stream progress updates)
        final_state = tutorial_graph.invoke(initial_state)
        
        # Update job with results
        job.progress = final_state.get("progress", 100)
        job.status = JobStatus.COMPLETED.value
        job.completed_at = datetime.utcnow()
        job.result = {
            "tutorial": final_state.get("tutorial_content", {}),
            "quality_score": final_state.get("quality_score", 0.0),
            "repositories_analyzed": len(final_state.get("analyzed_repos", [])),
            "errors": final_state.get("errors", []),
        }
        db.commit()
        
        logger.info(f"Tutorial generation completed for job {job_id}")
        
    except Exception as e:
        logger.error(f"Tutorial generation error: {e}")
        if job:
            job.status = JobStatus.FAILED.value
            job.error_message = str(e)
            db.commit()
        raise
    
    finally:
        db.close()

