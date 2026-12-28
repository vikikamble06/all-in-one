"""Optimize PDF API endpoints: compress, repair, OCR, and lightweight PDF inspection."""

import tempfile
from pathlib import Path
from typing import Optional

import fitz
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import PDF_EXTENSIONS, get_optional_user, stream_validate_and_save_upload

router = APIRouter(prefix="/api/pdf", tags=["Optimize PDF"])


@router.post("/inspect")
async def api_inspect_pdf(
    file: UploadFile = File(...),
    password: Optional[str] = Form(default=None),
):
    """Return metadata, page count, dimensions, and form fields for a PDF without persisting it."""
    with tempfile.TemporaryDirectory() as tmp:
        info = await stream_validate_and_save_upload(file, Path(tmp), PDF_EXTENSIONS)
        try:
            doc = fitz.open(str(info["path"]))
            is_encrypted = doc.is_encrypted
            if is_encrypted:
                if not password or not doc.authenticate(password):
                    doc.close()
                    return {
                        "filename": info["original_filename"],
                        "size_bytes": info["size_bytes"],
                        "is_encrypted": True,
                        "locked": True,
                        "page_count": 0,
                        "pages": [],
                        "form_fields": [],
                    }
            pages_info = []
            form_fields = []
            for idx, p in enumerate(doc):
                r = p.rect
                pages_info.append({"page": idx + 1, "width": round(r.width, 1), "height": round(r.height, 1), "rotation": p.rotation})
                for w in (p.widgets() or []):
                    form_fields.append({
                        "name": w.field_name or "",
                        "type": w.field_type_string or "Text",
                        "page": idx + 1,
                        "value": w.field_value,
                        "choices": list(w.choice_values) if getattr(w, "choice_values", None) else [],
                    })
            result = {
                "filename": info["original_filename"],
                "size_bytes": info["size_bytes"],
                "is_encrypted": is_encrypted,
                "locked": False,
                "page_count": doc.page_count,
                "metadata": doc.metadata or {},
                "pages": pages_info[:200],
                "form_fields": form_fields,
            }
            doc.close()
            return result
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not inspect PDF: {exc}")


@router.post("/compress", response_model=JobCreatedResponse)
async def api_compress_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="compress",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/repair", response_model=JobCreatedResponse)
async def api_repair_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="repair",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/ocr", response_model=JobCreatedResponse)
async def api_ocr_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="ocr",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )

