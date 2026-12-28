"""Jobs router: status polling, listing, download, cancel, retry, delete."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.jobs import cancel_job_flag, enqueue_job
from app.models import ProcessingJob, User
from app.schemas import JobCreatedResponse, JobListResponse, JobResponse
from app.security import get_optional_user, get_session_token, sanitize_filename
from app.storage import storage

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def _serialize_job(job: ProcessingJob) -> JobResponse:
    dl_url = f"/api/jobs/{job.id}/download" if job.status == "completed" and job.output_storage_key else None
    return JobResponse(
        id=job.id,
        tool=job.tool,
        status=job.status,
        progress=job.progress,
        message=job.message,
        input_size_bytes=job.input_size_bytes,
        output_filename=job.output_filename,
        output_mime_type=job.output_mime_type,
        output_size_bytes=job.output_size_bytes,
        result_metadata=job.result_metadata or {},
        warnings=job.warnings or [],
        error_message=job.error_message,
        processing_time_ms=job.processing_time_ms,
        download_url=dl_url,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        expires_at=job.expires_at,
    )


@router.get("", response_model=JobListResponse)
def list_jobs(
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    q = db.query(ProcessingJob)
    session_tok = get_session_token(request)
    if user:
        q = q.filter(ProcessingJob.user_id == user.id)
    elif session_tok:
        q = q.filter(ProcessingJob.session_token == session_tok)
    else:
        return JobListResponse(jobs=[], total=0)

    total = q.count()
    items = q.order_by(ProcessingJob.created_at.desc()).offset(offset).limit(limit).all()
    return JobListResponse(jobs=[_serialize_job(j) for j in items], total=total)


@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return _serialize_job(job)


def _resolve_ready_output(job_id: str, db: Session):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.status == "expired":
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This file has expired and been deleted for privacy.")
    if job.status != "completed" or not job.output_storage_key:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Output is not ready yet (current status: {job.status}).",
        )
    if job.expires_at:
        exp = job.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            storage.delete_job_files(job.id)
            job.status = "expired"
            job.output_storage_key = None
            db.commit()
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="This download link has expired.")

    local_path = storage.resolve_local_path(job.output_storage_key)
    if not local_path or not local_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Processed file is no longer available.")
    return job, local_path


@router.get("/{job_id}/preview")
def preview_job_output(job_id: str, db: Session = Depends(get_db)):
    """Serve processed PDF/image/text inline for previewing before download."""
    job, local_path = _resolve_ready_output(job_id, db)
    filename = sanitize_filename(job.output_filename or local_path.name)
    return FileResponse(
        path=str(local_path),
        media_type=job.output_mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, max-age=0",
        },
    )


@router.get("/{job_id}/download")
def download_job_output(
    job_id: str,
    filename: Optional[str] = Query(default=None, max_length=180),
    db: Session = Depends(get_db),
):
    job, local_path = _resolve_ready_output(job_id, db)
    default_name = job.output_filename or local_path.name
    actual_ext = Path(default_name).suffix.lower() or local_path.suffix.lower()

    if filename and filename.strip():
        cleaned = sanitize_filename(filename.strip())
        # Preserve real output file extension so users don't accidentally save broken filenames
        if actual_ext and not cleaned.lower().endswith(actual_ext):
            cleaned = f"{Path(cleaned).stem}{actual_ext}"
        download_name = cleaned
    else:
        download_name = sanitize_filename(default_name)

    return FileResponse(
        path=str(local_path),
        filename=download_name,
        media_type=job.output_mime_type or "application/octet-stream",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, max-age=0",
        },
    )


@router.post("/{job_id}/cancel", response_model=JobResponse)
def cancel_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.status in ("completed", "failed", "expired", "cancelled"):
        return _serialize_job(job)
    cancel_job_flag(job_id)
    job.status = "cancelled"
    job.message = "Cancellation requested."
    job.completed_at = datetime.now(timezone.utc)
    db.commit()
    return _serialize_job(job)


@router.post("/{job_id}/retry", response_model=JobCreatedResponse)
def retry_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.status == "expired":
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Cannot retry an expired job; please upload the file again.")
    if job.status not in ("failed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only failed or cancelled jobs can be retried.")
    job.status = "queued"
    job.progress = 0
    job.message = "Retrying job..."
    job.error_message = None
    db.commit()
    enqueue_job(job_id)
    return JobCreatedResponse(
        job_id=job_id,
        status="queued",
        tool=job.tool,
        message="Job re-queued for processing.",
        status_url=f"/api/jobs/{job_id}",
        download_url=f"/api/jobs/{job_id}/download",
    )


@router.delete("/{job_id}", status_code=status.HTTP_200_OK)
def delete_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    storage.delete_job_files(job.id)
    db.delete(job)
    db.commit()
    return {"deleted": True, "job_id": job_id}

