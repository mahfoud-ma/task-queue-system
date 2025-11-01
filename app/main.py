"""FastAPI application for task queue system"""

import asyncio
import json
from datetime import datetime
from typing import Optional
from uuid import UUID
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db, init_db
from app.models import Job, JobStatus
from app.schemas import JobCreate, JobResponse, JobListResponse, JobStatusUpdate
from app.tasks import dispatch_task

# Create FastAPI app
app = FastAPI(
    title="Task Queue System",
    description="Async task queue system with FastAPI, Celery, and RabbitMQ",
    version="1.0.0",
)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    # Skip init_db() - tables should be created via migration or init script
    pass


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information"""
    return {
        "name": "Task Queue System",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "submit_job": "POST /jobs",
            "get_job": "GET /jobs/{id}",
            "list_jobs": "GET /jobs",
            "stream_job": "GET /jobs/{id}/stream"
        }
    }


@app.post("/jobs", response_model=JobResponse, status_code=201, tags=["Jobs"])
async def create_job(job_create: JobCreate, db: Session = Depends(get_db)):
    """
    Submit a new job to the queue.

    Supported job types:
    - **email**: Send an email (simulated)
        - Required fields: to, subject
    - **image_resize**: Resize an image (simulated)
        - Required fields: image_url, width, height

    Returns the created job with status PENDING.
    """
    # Validate job type
    valid_types = ["email", "image_resize"]
    if job_create.type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid job type. Must be one of: {', '.join(valid_types)}"
        )

    # Validate required fields based on job type
    if job_create.type == "email":
        required_fields = ["to", "subject"]
        missing = [f for f in required_fields if f not in job_create.data]
        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required fields for email: {', '.join(missing)}"
            )
    elif job_create.type == "image_resize":
        required_fields = ["image_url", "width", "height"]
        missing = [f for f in required_fields if f not in job_create.data]
        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required fields for image_resize: {', '.join(missing)}"
            )

    # Create job in database
    job = Job(
        type=job_create.type,
        status=JobStatus.PENDING,
        input_data=job_create.data,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Dispatch task to Celery
    try:
        task_result = dispatch_task(str(job.id), job.type, job_create.data)
        job.celery_task_id = task_result.id
        db.commit()
        db.refresh(job)
    except Exception as e:
        job.status = JobStatus.FAILED
        job.error_message = f"Failed to dispatch task: {str(e)}"
        db.commit()
        db.refresh(job)

    return job


@app.get("/jobs/{job_id}", response_model=JobResponse, tags=["Jobs"])
async def get_job(job_id: UUID, db: Session = Depends(get_db)):
    """
    Get the status and details of a specific job.

    Returns:
    - Job details including current status, result (if completed), and error message (if failed)
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/jobs", response_model=JobListResponse, tags=["Jobs"])
async def list_jobs(
    status: Optional[JobStatus] = Query(None, description="Filter by status"),
    job_type: Optional[str] = Query(None, description="Filter by job type"),
    limit: int = Query(50, ge=1, le=100, description="Number of jobs to return"),
    offset: int = Query(0, ge=0, description="Number of jobs to skip"),
    db: Session = Depends(get_db)
):
    """
    List recent jobs with optional filtering.

    Query parameters:
    - **status**: Filter by job status (PENDING, PROCESSING, COMPLETED, FAILED)
    - **job_type**: Filter by job type (email, image_resize)
    - **limit**: Maximum number of jobs to return (1-100, default: 50)
    - **offset**: Number of jobs to skip for pagination
    """
    query = db.query(Job)

    # Apply filters
    if status:
        query = query.filter(Job.status == status)
    if job_type:
        query = query.filter(Job.type == job_type)

    # Get total count
    total = query.count()

    # Get jobs with pagination
    jobs = query.order_by(Job.created_at.desc()).offset(offset).limit(limit).all()

    return JobListResponse(jobs=jobs, total=total)


@app.get("/jobs/{job_id}/stream", tags=["Jobs"])
async def stream_job_status(job_id: UUID, db: Session = Depends(get_db)):
    """
    Stream real-time updates for a job using Server-Sent Events (SSE).

    This endpoint establishes a persistent connection and sends status updates
    as the job progresses through its lifecycle.

    The connection will automatically close when the job reaches a terminal state
    (COMPLETED or FAILED).
    """
    # Check if job exists
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator():
        """Generate SSE events for job status updates"""
        last_status = None
        last_updated = None

        while True:
            # Refresh job from database
            db_instance = next(get_db())
            try:
                job = db_instance.query(Job).filter(Job.id == job_id).first()
                if not job:
                    yield f"event: error\ndata: {json.dumps({'error': 'Job not found'})}\n\n"
                    break

                # Send update if status changed or data updated
                if job.status != last_status or job.updated_at != last_updated:
                    status_update = JobStatusUpdate(
                        id=job.id,
                        status=job.status,
                        result=job.result,
                        error_message=job.error_message,
                        updated_at=job.updated_at
                    )

                    # Convert to dict and handle enum/UUID serialization
                    data = status_update.model_dump()
                    data['id'] = str(data['id'])
                    data['status'] = data['status'].value
                    data['updated_at'] = data['updated_at'].isoformat()

                    yield f"event: status\ndata: {json.dumps(data)}\n\n"

                    last_status = job.status
                    last_updated = job.updated_at

                # Close connection if job is in terminal state
                if job.status in [JobStatus.COMPLETED, JobStatus.FAILED]:
                    yield f"event: close\ndata: {json.dumps({'message': 'Job finished'})}\n\n"
                    break

            finally:
                db_instance.close()

            # Wait before checking again
            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }
