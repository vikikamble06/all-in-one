"""Universal preview, safe Unicode rename, download, and delete API endpoints for all processed jobs."""

import re
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ProcessingJob
from app.routers.jobs import _resolve_ready_output
from app.storage import storage
from preview.excel_preview import extract_excel_preview
from preview.office_preview import get_office_preview_metadata, render_office_page_png
from preview.pdf_preview import get_pdf_preview_metadata, render_pdf_page_png

router = APIRouter(tags=["Preview & Files"])


class RenameRequest(BaseModel):
    new_name: str = Field(min_length=1, max_length=160)


def safe_unicode_filename(raw_name: str, required_ext: str) -> str:
    """Sanitize a user-chosen filename while preserving Unicode letters and locking the real output extension."""
    # Strip path traversal segments
    base = Path(raw_name.replace("\\", "/")).name.strip()
    # Remove OS-forbidden characters only (keeps Unicode letters/digits/spaces/hyphens/underscores)
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(" .")
    if not base:
        base = "document"
    ext = required_ext.lower() if required_ext else ""
    if ext and not ext.startswith("."):
        ext = f".{ext}"
    # Strip any duplicate matching extension(s) typed by the user
    while ext and base.lower().endswith(ext):
        base = base[: -len(ext)].rstrip(" .")
    if not base:
        base = "document"
    return f"{base[:150]}{ext}"


@router.post("/api/preview/{job_id}")
@router.get("/api/preview/{job_id}/metadata")
def get_job_preview_metadata(job_id: str, db: Session = Depends(get_db)):
    job, local_path = _resolve_ready_output(job_id, db)
    ext = (Path(job.output_filename or local_path.name).suffix or local_path.suffix).lower()
    cache_dir = storage.job_dir(job_id) / "preview_cache"

    if ext == ".pdf":
        return get_pdf_preview_metadata(local_path)
    if ext == ".xlsx":
        return extract_excel_preview(local_path)
    if ext in (".docx", ".pptx"):
        return get_office_preview_metadata(local_path, cache_dir)
    if ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"):
        return {"format": ext.lstrip("."), "preview_type": "image", "page_count": 1, "pages": [{"page": 1}]}
    if ext in (".md", ".txt"):
        txt = local_path.read_text(encoding="utf-8", errors="replace")[:50000]
        return {"format": ext.lstrip("."), "preview_type": "text", "page_count": 1, "content": txt}
    return {"format": ext.lstrip("."), "preview_type": "archive", "page_count": 0, "pages": []}


@router.get("/api/preview/{job_id}/pages")
def get_job_preview_pages(job_id: str, db: Session = Depends(get_db)):
    meta = get_job_preview_metadata(job_id, db)
    count = meta.get("page_count", 0)
    return {
        "job_id": job_id,
        "format": meta.get("format"),
        "preview_type": meta.get("preview_type"),
        "page_count": count,
        "pages": [
            {"page": i + 1, "image_url": f"/api/preview/{job_id}/page/{i + 1}"}
            for i in range(count)
        ],
    }


@router.get("/api/preview/{job_id}/page/{page_num}")
def get_job_preview_page_image(
    job_id: str,
    page_num: int,
    dpi: int = Query(default=130, ge=60, le=200),
    db: Session = Depends(get_db),
):
    job, local_path = _resolve_ready_output(job_id, db)
    ext = (Path(job.output_filename or local_path.name).suffix or local_path.suffix).lower()
    cache_dir = storage.job_dir(job_id) / "preview_cache"

    if ext == ".pdf":
        png = render_pdf_page_png(local_path, page_num, dpi=dpi)
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "no-store"})
    if ext in (".docx", ".pptx"):
        png = render_office_page_png(local_path, cache_dir, page_num, dpi=dpi)
        if not png:
            raise HTTPException(status_code=501, detail="Visual preview unavailable for this Office file.")
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "no-store"})
    if ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"):
        return FileResponse(path=str(local_path), media_type=job.output_mime_type or "image/png")
    raise HTTPException(status_code=400, detail=f"Page image preview is not supported for '{ext}'.")


@router.post("/api/files/{job_id}/rename")
def rename_job_output(job_id: str, payload: RenameRequest, db: Session = Depends(get_db)):
    job, local_path = _resolve_ready_output(job_id, db)
    current_name = job.output_filename or local_path.name
    actual_ext = Path(current_name).suffix.lower() or local_path.suffix.lower()
    final_name = safe_unicode_filename(payload.new_name, actual_ext)

    job.output_filename = final_name
    db.commit()
    return {
        "job_id": job_id,
        "output_filename": final_name,
        "download_url": f"/api/files/{job_id}/download",
    }


@router.get("/api/files/{job_id}/download")
def download_file_v2(
    job_id: str,
    filename: Optional[str] = Query(default=None, max_length=180),
    db: Session = Depends(get_db),
):
    job, local_path = _resolve_ready_output(job_id, db)
    current_name = job.output_filename or local_path.name
    actual_ext = Path(current_name).suffix.lower() or local_path.suffix.lower()
    download_name = safe_unicode_filename(filename, actual_ext) if filename else safe_unicode_filename(current_name, actual_ext)

    return FileResponse(
        path=str(local_path),
        filename=download_name,
        media_type=job.output_mime_type or "application/octet-stream",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, max-age=0",
        },
    )


@router.delete("/api/files/{job_id}")
def delete_file_v2(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    storage.delete_job_files(job.id)
    db.delete(job)
    db.commit()
    return {"deleted": True, "job_id": job_id}

