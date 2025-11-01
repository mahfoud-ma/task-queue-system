"""Celery tasks for job processing"""

import time
import random
import uuid
from datetime import datetime
from celery import Task
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Job, JobStatus


class DatabaseTask(Task):
    """Base task class that provides database session"""
    _db = None

    @property
    def db(self):
        if self._db is None:
            self._db = SessionLocal()
        return self._db


@celery_app.task(bind=True, base=DatabaseTask, max_retries=3, name="app.tasks.process_email")
def process_email(self, job_id: str, data: dict):
    """
    Process email sending task (simulated).

    Args:
        job_id: UUID of the job in the database
        data: Dictionary containing email data (to, subject)

    Returns:
        dict: Result containing message_id and sent_at
    """
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        job.status = JobStatus.PROCESSING
        job.celery_task_id = self.request.id
        db.commit()

        # Simulate email processing (2-3 seconds)
        processing_time = random.uniform(2, 3)
        time.sleep(processing_time)

        # Randomly simulate failure for testing (10% chance)
        if random.random() < 0.1:
            raise Exception("Simulated email sending failure")

        result = {
            "message_id": str(uuid.uuid4()),
            "sent_at": datetime.utcnow().isoformat(),
            "to": data.get("to"),
            "subject": data.get("subject"),
            "status": "delivered"
        }

        job.status = JobStatus.COMPLETED
        job.result = result
        job.error_message = None
        job.updated_at = datetime.utcnow()
        db.commit()

        return result

    except Exception as exc:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            job.retry_count += 1
            job.updated_at = datetime.utcnow()
            db.commit()

        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=5 ** self.request.retries)
        raise

    finally:
        db.close()


@celery_app.task(bind=True, base=DatabaseTask, max_retries=3, name="app.tasks.process_image_resize")
def process_image_resize(self, job_id: str, data: dict):
    """
    Process image resize task (simulated).

    Args:
        job_id: UUID of the job in the database
        data: Dictionary containing image data (image_url, width, height)

    Returns:
        dict: Result containing resized_url and size
    """
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        job.status = JobStatus.PROCESSING
        job.celery_task_id = self.request.id
        db.commit()

        # Simulate image processing (3-5 seconds)
        processing_time = random.uniform(3, 5)
        time.sleep(processing_time)

        # Randomly simulate failure for testing (10% chance)
        if random.random() < 0.1:
            raise Exception("Simulated image processing failure")

        result = {
            "resized_url": f"http://fake-cdn.com/resized/{uuid.uuid4()}.jpg",
            "size": f"{random.uniform(0.5, 2.5):.2f}MB",
            "width": data.get("width"),
            "height": data.get("height"),
            "original_url": data.get("image_url"),
            "processed_at": datetime.utcnow().isoformat()
        }

        job.status = JobStatus.COMPLETED
        job.result = result
        job.error_message = None
        job.updated_at = datetime.utcnow()
        db.commit()

        return result

    except Exception as exc:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            job.retry_count += 1
            job.updated_at = datetime.utcnow()
            db.commit()

        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=5 ** self.request.retries)
        raise

    finally:
        db.close()


# Task dispatcher
TASK_HANDLERS = {
    "email": process_email,
    "image_resize": process_image_resize,
}


def dispatch_task(job_id: str, job_type: str, data: dict):
    """
    Dispatch a task to the appropriate handler.

    Args:
        job_id: UUID of the job
        job_type: Type of job (email, image_resize)
        data: Job input data

    Returns:
        Celery AsyncResult
    """
    handler = TASK_HANDLERS.get(job_type)
    if not handler:
        raise ValueError(f"Unknown task type: {job_type}")

    return handler.apply_async(args=[str(job_id), data])
