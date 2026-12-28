"""Database models for PDF Master Pro."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False, default="")
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    plan_id = Column(String(36), ForeignKey("subscription_plans.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    preferences = relationship("UserPreferences", back_populates="user", uselist=False, cascade="all, delete-orphan")
    jobs = relationship("ProcessingJob", back_populates="user")
    history = relationship("ProcessingHistory", back_populates="user", cascade="all, delete-orphan")


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    id = Column(String(36), primary_key=True, default=new_uuid)
    name = Column(String(60), unique=True, nullable=False)
    max_file_size_mb = Column(Integer, nullable=False, default=100)
    daily_job_limit = Column(Integer, nullable=False, default=100)
    features = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserPreferences(Base):
    __tablename__ = "user_preferences"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    theme = Column(String(20), nullable=False, default="light")
    default_compression = Column(String(30), nullable=False, default="recommended")
    default_ocr_language = Column(String(20), nullable=False, default="eng")
    auto_delete_minutes = Column(Integer, nullable=False, default=60)
    settings_json = Column(JSON, nullable=False, default=dict)

    user = relationship("User", back_populates="preferences")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    session_token = Column(String(64), nullable=True, index=True)
    tool = Column(String(64), nullable=False, index=True)
    status = Column(String(24), nullable=False, default="queued", index=True)
    # statuses: queued, processing, completed, failed, cancelled, expired
    progress = Column(Integer, nullable=False, default=0)
    message = Column(String(500), nullable=False, default="Queued for processing")
    options = Column(JSON, nullable=False, default=dict)

    # Output metadata
    output_filename = Column(String(255), nullable=True)
    output_storage_key = Column(String(512), nullable=True)
    output_mime_type = Column(String(120), nullable=True)
    output_size_bytes = Column(Integer, nullable=True)
    input_size_bytes = Column(Integer, nullable=False, default=0)
    result_metadata = Column(JSON, nullable=False, default=dict)
    warnings = Column(JSON, nullable=False, default=list)
    error_message = Column(Text, nullable=True)

    # Timing & lifecycle
    celery_task_id = Column(String(128), nullable=True)
    processing_time_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)

    user = relationship("User", back_populates="jobs")
    files = relationship("FileMetadata", back_populates="job", cascade="all, delete-orphan")


class FileMetadata(Base):
    __tablename__ = "file_metadata"

    id = Column(String(36), primary_key=True, default=new_uuid)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(16), nullable=False, default="input")  # input | output
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    storage_key = Column(String(512), nullable=False)
    mime_type = Column(String(120), nullable=False)
    extension = Column(String(24), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=True)
    page_count = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    job = relationship("ProcessingJob", back_populates="files")


class ProcessingHistory(Base):
    __tablename__ = "processing_history"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True)
    tool = Column(String(64), nullable=False)
    status = Column(String(24), nullable=False)
    input_size_bytes = Column(Integer, nullable=False, default=0)
    output_size_bytes = Column(Integer, nullable=True)
    processing_time_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="history")

