"""Background job execution engine: Celery + Redis when enabled, ThreadPoolExecutor fallback locally."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from app.celery_app import celery_app
from app.config import get_settings
from app.database import SessionLocal
from app.models import FileMetadata, ProcessingHistory, ProcessingJob
from app.storage import storage
from app.services import (
    ai_service,
    convert_from_pdf_service,
    convert_to_pdf_service,
    edit_service,
    image_service,
    optimize_service,
    organize_service,
    security_service,
)
from app.services.utils import ProcessingError

logger = logging.getLogger("pdf_master_pro.jobs")
settings = get_settings()

_executor = ThreadPoolExecutor(max_workers=settings.worker_concurrency)
_cancelled_jobs = set()


def cancel_job_flag(job_id: str) -> None:
    _cancelled_jobs.add(job_id)


def _update_job(db, job: ProcessingJob, **kwargs) -> None:
    for k, v in kwargs.items():
        setattr(job, k, v)
    db.commit()


def _dispatch_tool(
    tool: str,
    input_paths: List[Path],
    output_dir: Path,
    options: Dict[str, Any],
    progress_cb: Callable[[int, str], None],
) -> Dict[str, Any]:
    if tool == "merge":
        return organize_service.merge_pdfs(input_paths, output_dir, options, progress_cb)
    if tool == "split":
        return organize_service.split_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "remove-pages":
        return organize_service.remove_pages(input_paths[0], output_dir, options, progress_cb)
    if tool == "extract-pages":
        return organize_service.extract_pages(input_paths[0], output_dir, options, progress_cb)
    if tool == "organize":
        return organize_service.organize_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "scan-to-pdf":
        return organize_service.scan_to_pdf(input_paths, output_dir, options, progress_cb)
    if tool == "compress":
        return optimize_service.compress_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "repair":
        return optimize_service.repair_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "ocr":
        return optimize_service.ocr_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "word-to-pdf":
        from converters.word_converter import convert_word_to_pdf
        return convert_word_to_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "powerpoint-to-pdf":
        from converters.powerpoint_converter import convert_powerpoint_to_pdf
        return convert_powerpoint_to_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "excel-to-pdf":
        from converters.excel_converter import convert_excel_to_pdf
        return convert_excel_to_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "to-pdf":
        if len(input_paths) == 1 and input_paths[0].suffix.lower() in {".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}:
            return convert_to_pdf_service.office_to_pdf(input_paths[0], output_dir, options, progress_cb)
        if len(input_paths) == 1 and input_paths[0].suffix.lower() in {".html", ".htm"}:
            html_str = input_paths[0].read_text(encoding="utf-8", errors="replace")
            return convert_to_pdf_service.html_to_pdf(html_str, output_dir, options, progress_cb)
        return convert_to_pdf_service.images_to_pdf(input_paths, output_dir, options, progress_cb)
    if tool == "html-to-pdf":
        return convert_to_pdf_service.html_to_pdf(str(options.get("html", "")), output_dir, options, progress_cb)
    if tool == "pdf-to-jpg":
        return convert_from_pdf_service.pdf_to_jpg(input_paths[0], output_dir, options, progress_cb)
    if tool == "pdf-to-word":
        return convert_from_pdf_service.pdf_to_word(input_paths[0], output_dir, options, progress_cb)
    if tool == "pdf-to-powerpoint":
        return convert_from_pdf_service.pdf_to_powerpoint(input_paths[0], output_dir, options, progress_cb)
    if tool == "pdf-to-excel":
        return convert_from_pdf_service.pdf_to_excel(input_paths[0], output_dir, options, progress_cb)
    if tool == "pdf-to-pdfa":
        return convert_from_pdf_service.pdf_to_pdfa(input_paths[0], output_dir, options, progress_cb)
    if tool == "rotate":
        return edit_service.rotate_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "page-numbers":
        return edit_service.add_page_numbers(input_paths[0], output_dir, options, progress_cb)
    if tool == "watermark":
        wm_img = input_paths[1] if len(input_paths) > 1 else None
        return edit_service.add_watermark(input_paths[0], output_dir, options, wm_img, progress_cb)
    if tool == "crop":
        return edit_service.crop_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "edit":
        return edit_service.edit_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "forms":
        return edit_service.inspect_or_fill_forms(input_paths[0], output_dir, options, progress_cb)
    if tool == "protect":
        return security_service.protect_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "unlock":
        return security_service.unlock_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "sign":
        sig_img = input_paths[1] if len(input_paths) > 1 else None
        return security_service.sign_pdf(input_paths[0], output_dir, options, sig_img, progress_cb)
    if tool == "redact":
        return security_service.redact_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "compare":
        if len(input_paths) < 2:
            raise ProcessingError("Please upload two PDF files to compare.")
        return security_service.compare_pdfs(input_paths[0], input_paths[1], output_dir, options, progress_cb)
    if tool == "summarize":
        return ai_service.summarize_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "translate":
        return ai_service.translate_pdf(input_paths[0], output_dir, options, progress_cb)
    if tool == "to-markdown":
        return ai_service.pdf_to_markdown(input_paths[0], output_dir, options, progress_cb)
    if tool == "image-compress":
        return image_service.compress_image(input_paths[0], output_dir, options, progress_cb)
    if tool == "image-convert":
        return image_service.convert_image(input_paths[0], output_dir, options, progress_cb)
    if tool == "image-resize":
        return image_service.resize_image(input_paths[0], output_dir, options, progress_cb)
    if tool == "image-crop":
        return image_service.crop_image(input_paths[0], output_dir, options, progress_cb)
    if tool == "extract-images":
        return image_service.extract_images_from_pdf(input_paths[0], output_dir, options, progress_cb)

    raise ProcessingError(f"Unknown processing tool: '{tool}'", status_code=400)


def execute_job(job_id: str) -> None:
    """Execute a queued ProcessingJob safely and persist results & metadata."""
    db = SessionLocal()
    start_ts = time.perf_counter()
    try:
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not job or job.status in ("cancelled", "expired"):
            return

        _update_job(
            db,
            job,
            status="processing",
            progress=5,
            message="Starting processing...",
            started_at=datetime.now(timezone.utc),
        )

        # Gather ordered input files
        input_records = (
            db.query(FileMetadata)
            .filter(FileMetadata.job_id == job_id, FileMetadata.role == "input")
            .order_by(FileMetadata.created_at.asc())
            .all()
        )
        input_paths: List[Path] = []
        for rec in input_records:
            resolved = storage.resolve_local_path(rec.storage_key)
            if resolved:
                input_paths.append(resolved)

        if not input_paths and job.tool != "html-to-pdf":
            raise ProcessingError("Input files are missing or expired.")

        def progress_cb(pct: int, msg: str) -> None:
            if job_id in _cancelled_jobs:
                raise ProcessingError("Job cancelled by user.", status_code=499)
            _update_job(db, job, progress=max(0, min(99, pct)), message=msg)

        output_dir = storage.outputs_dir(job_id)
        run_opts = dict(job.options or {})
        if input_records and "original_filename" not in run_opts:
            run_opts["original_filename"] = input_records[0].original_filename
        result = _dispatch_tool(job.tool, input_paths, output_dir, run_opts, progress_cb)

        if job_id in _cancelled_jobs:
            _cancelled_jobs.discard(job_id)
            _update_job(db, job, status="cancelled", message="Job cancelled by user.", completed_at=datetime.now(timezone.utc))
            return

        out_path: Path = result["output_path"]
        out_name: str = result["output_filename"]
        out_mime: str = result["output_mime_type"]
        storage_key = storage.save_output(job_id, out_path, out_name)
        out_size = out_path.stat().st_size
        elapsed_ms = int((time.perf_counter() - start_ts) * 1000)

        out_meta = FileMetadata(
            job_id=job_id,
            role="output",
            original_filename=out_name,
            stored_filename=out_name,
            storage_key=storage_key,
            mime_type=out_mime,
            extension=out_path.suffix.lower(),
            size_bytes=out_size,
        )
        db.add(out_meta)

        res_meta = dict(result.get("metadata", {}))
        if input_records and "original_filename" not in res_meta:
            res_meta["original_filename"] = input_records[0].original_filename
        if input_records and "original_format" not in res_meta:
            res_meta["original_format"] = input_records[0].extension.lstrip(".").upper()
        if "output_format" not in res_meta:
            res_meta["output_format"] = out_path.suffix.lstrip(".").upper()

        _update_job(
            db,
            job,
            status="completed",
            progress=100,
            message="Processing completed successfully.",
            output_filename=out_name,
            output_storage_key=storage_key,
            output_mime_type=out_mime,
            output_size_bytes=out_size,
            result_metadata=res_meta,
            warnings=result.get("warnings", []),
            processing_time_ms=elapsed_ms,
            completed_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.file_retention_minutes),
        )

        # Record processing history without storing document content
        db.add(
            ProcessingHistory(
                user_id=job.user_id,
                job_id=job.id,
                tool=job.tool,
                status="completed",
                input_size_bytes=job.input_size_bytes,
                output_size_bytes=out_size,
                processing_time_ms=elapsed_ms,
            )
        )
        db.commit()

    except ProcessingError as exc:
        logger.info("Job %s failed with ProcessingError: %s", job_id, exc.message)
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if job:
            status_val = "cancelled" if exc.status_code == 499 else "failed"
            _update_job(
                db,
                job,
                status=status_val,
                message=exc.message,
                error_message=exc.message,
                processing_time_ms=int((time.perf_counter() - start_ts) * 1000),
                completed_at=datetime.now(timezone.utc),
            )
            _cancelled_jobs.discard(job_id)
    except Exception as exc:
        logger.exception("Job %s crashed unexpectedly", job_id)
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if job:
            _update_job(
                db,
                job,
                status="failed",
                message="An unexpected error occurred while processing the file.",
                error_message=f"{type(exc).__name__}: {str(exc)[:300]}",
                processing_time_ms=int((time.perf_counter() - start_ts) * 1000),
                completed_at=datetime.now(timezone.utc),
            )
    finally:
        db.close()


def enqueue_job(job_id: str) -> None:
    """Dispatch job to Celery worker if configured, otherwise execute in local ThreadPoolExecutor."""
    if settings.use_celery and celery_app is not None:
        task = celery_execute_job.delay(job_id)
        db = SessionLocal()
        try:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if job:
                job.celery_task_id = task.id
                db.commit()
        finally:
            db.close()
    else:
        _executor.submit(execute_job, job_id)


def cleanup_expired_jobs() -> int:
    """Remove expired temporary files and mark jobs expired."""
    db = SessionLocal()
    removed = 0
    try:
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(minutes=settings.file_retention_minutes)
        expired_jobs = (
            db.query(ProcessingJob)
            .filter(
                (ProcessingJob.expires_at < now)
                | ((ProcessingJob.expires_at.is_(None)) & (ProcessingJob.created_at < cutoff))
            )
            .filter(ProcessingJob.status != "expired")
            .all()
        )
        for job in expired_jobs:
            storage.delete_job_files(job.id)
            job.status = "expired"
            job.output_storage_key = None
            removed += 1
        db.commit()
    except Exception:
        logger.exception("Error during expired job cleanup")
    finally:
        db.close()
    return removed


if celery_app is not None:
    @celery_app.task(name="app.jobs.execute_job")
    def celery_execute_job(job_id: str) -> None:
        execute_job(job_id)

    @celery_app.task(name="app.jobs.cleanup_expired_jobs_task")
    def cleanup_expired_jobs_task() -> int:
        return cleanup_expired_jobs()

