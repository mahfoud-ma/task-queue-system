"""Celery application configuration"""

import os
from celery import Celery

# Get broker and backend URLs from environment
CELERY_BROKER_URL = os.getenv(
    "CELERY_BROKER_URL",
    "amqp://guest:guest@localhost:5672/"
)

CELERY_RESULT_BACKEND = os.getenv(
    "CELERY_RESULT_BACKEND",
    "redis://localhost:6379/0"
)

# Create Celery application
celery_app = Celery(
    "task_queue",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=["app.tasks"]  # Include tasks module
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes
    task_soft_time_limit=240,  # 4 minutes
    worker_prefetch_multiplier=1,  # Process one task at a time
    worker_max_tasks_per_child=1000,  # Recycle worker after 1000 tasks
    task_acks_late=True,  # Acknowledge task after it's completed
    task_reject_on_worker_lost=True,  # Reject task if worker dies
)

# Task routing (optional, for future expansion)
# Disabled for now - all tasks go to default queue
# celery_app.conf.task_routes = {
#     "app.tasks.process_email": {"queue": "email"},
#     "app.tasks.process_image_resize": {"queue": "image"},
# }
