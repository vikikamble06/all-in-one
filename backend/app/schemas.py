"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
    code: str = "BAD_REQUEST"


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tool: str
    status: str
    progress: int
    message: str
    input_size_bytes: int
    output_filename: Optional[str] = None
    output_mime_type: Optional[str] = None
    output_size_bytes: Optional[int] = None
    result_metadata: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    processing_time_ms: Optional[int] = None
    download_url: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class JobCreatedResponse(BaseModel):
    job_id: str
    status: str
    tool: str
    message: str
    status_url: str
    download_url: str


class JobListResponse(BaseModel):
    jobs: List[JobResponse]
    total: int


class UserRegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class UserLoginRequest(BaseModel):
    email: str
    password: str


class UserPreferencesSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    theme: str = "light"
    default_compression: str = "recommended"
    default_ocr_language: str = "eng"
    auto_delete_minutes: int = Field(default=60, ge=5, le=1440)
    settings_json: Dict[str, Any] = Field(default_factory=dict)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    database: str
    storage: str
    queue: str
    capabilities: Dict[str, bool]


class AiQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class HistoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: Optional[str] = None
    tool: str
    status: str
    input_size_bytes: int
    output_size_bytes: Optional[int] = None
    processing_time_ms: Optional[int] = None
    created_at: datetime

