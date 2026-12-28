"""Shared router helper to create validated ProcessingJobs from uploaded files."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.jobs import enqueue_job
from app.models import FileMetadata, ProcessingJob, User
from app.schemas import JobCreatedResponse
from app.security import get_session_token, stream_validate_and_save_upload
from app.storage import storage

settings = get_settings()


def parse_json_options(raw: Optional[str]) -> Dict[str, Any]:
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
        return {}
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON in options field.",
        )


async def create_job_with_uploads(
    *,
    db: Session,
    request: Request,
    tool: str,
    files: List[UploadFile],
    allowed_extensions: Set[str],
    options: Dict[str, Any],
    user: Optional[User] = None,
    min_files: int = 1,
    max_files: Optional[int] = None,
) -> JobCreatedResponse:
    limit_max = max_files or settings.max_files_per_job
    if len(files) < min_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please upload at least {min_files} file(s) for '{tool}'.",
        )
    if len(files) > limit_max:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {limit_max} file(s) allowed per '{tool}' job.",
        )

    job_id = str(uuid.uuid4())
    inputs_dir = storage.inputs_dir(job_id)
    saved_metas: List[FileMetadata] = []
    total_input_size = 0

    try:
        for upload in files:
            info = await stream_validate_and_save_upload(upload, inputs_dir, allowed_extensions)
            total_input_size += info["size_bytes"]
            storage_key = f"jobs/{job_id}/inputs/{info['stored_filename']}"
            if settings.storage_backend == "s3" and storage.s3_client:
                storage.s3_client.upload_file(str(info["path"]), settings.s3_bucket_name, storage_key)
            saved_metas.append(
                FileMetadata(
                    job_id=job_id,
                    role="input",
                    original_filename=info["original_filename"],
                    stored_filename=info["stored_filename"],
                    storage_key=storage_key,
                    mime_type=info["mime_type"],
                    extension=info["extension"],
                    size_bytes=info["size_bytes"],
                    sha256=info["sha256"],
                )
            )
    except Exception:
        storage.delete_job_files(job_id)
        raise

    job = ProcessingJob(
        id=job_id,
        user_id=user.id if user else None,
        session_token=get_session_token(request),
        tool=tool,
        status="queued",
        progress=0,
        message="Job queued for processing.",
        options=options,
        input_size_bytes=total_input_size,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.file_retention_minutes),
    )
    db.add(job)
    for m in saved_metas:
        db.add(m)
    db.commit()

    enqueue_job(job_id)

    return JobCreatedResponse(
        job_id=job_id,
        status="queued",
        tool=tool,
        message="Job queued for processing.",
        status_url=f"/api/jobs/{job_id}",
        download_url=f"/api/jobs/{job_id}/download",
    )


def create_job_without_uploads(
    *,
    db: Session,
    request: Request,
    tool: str,
    options: Dict[str, Any],
    input_size_bytes: int = 0,
    user: Optional[User] = None,
) -> JobCreatedResponse:
    job_id = str(uuid.uuid4())
    job = ProcessingJob(
        id=job_id,
        user_id=user.id if user else None,
        session_token=get_session_token(request),
        tool=tool,
        status="queued",
        progress=0,
        message="Job queued for processing.",
        options=options,
        input_size_bytes=input_size_bytes,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.file_retention_minutes),
    )
    db.add(job)
    db.commit()

    enqueue_job(job_id)

    return JobCreatedResponse(
        job_id=job_id,
        status="queued",
        tool=tool,
        message="Job queued for processing.",
        status_url=f"/api/jobs/{job_id}",
        download_url=f"/api/jobs/{job_id}/download",
    )

