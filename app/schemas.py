"""Pydantic schemas for request/response validation"""

from datetime import datetime
from typing import Optional, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field
from app.models import JobStatus


class JobCreate(BaseModel):
    """Schema for creating a new job"""
    type: str = Field(..., description="Type of job (email or image_resize)")
    data: Dict[str, Any] = Field(..., description="Job input data")

    class Config:
        json_schema_extra = {
            "example": {
                "type": "email",
                "data": {
                    "to": "user@example.com",
                    "subject": "Hello World"
                }
            }
        }


class JobResponse(BaseModel):
    """Schema for job response"""
    id: UUID
    type: str
    status: JobStatus
    input_data: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    retry_count: int
    created_at: datetime
    updated_at: datetime
    celery_task_id: Optional[str] = None

    class Config:
        from_attributes = True
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
            JobStatus: lambda v: v.value
        }


class JobListResponse(BaseModel):
    """Schema for list of jobs"""
    jobs: list[JobResponse]
    total: int


class JobStatusUpdate(BaseModel):
    """Schema for SSE status updates"""
    id: UUID
    status: JobStatus
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    updated_at: datetime

    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
            JobStatus: lambda v: v.value
        }
