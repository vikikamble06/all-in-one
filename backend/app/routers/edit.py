"""Edit PDF API endpoints: rotate, page-numbers, watermark, crop, edit, forms."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import IMAGE_EXTENSIONS, PDF_EXTENSIONS, get_optional_user

router = APIRouter(prefix="/api/pdf", tags=["Edit PDF"])


@router.post("/rotate", response_model=JobCreatedResponse)
async def api_rotate_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="rotate", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/page-numbers", response_model=JobCreatedResponse)
async def api_page_numbers(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="page-numbers", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/watermark", response_model=JobCreatedResponse)
async def api_watermark_pdf(
    request: Request,
    file: UploadFile = File(...),
    watermark_image: Optional[UploadFile] = File(default=None),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    upload_list = [file]
    allowed = set(PDF_EXTENSIONS)
    if watermark_image and watermark_image.filename:
        upload_list.append(watermark_image)
        allowed |= IMAGE_EXTENSIONS
    return await create_job_with_uploads(
        db=db, request=request, tool="watermark", files=upload_list,
        allowed_extensions=allowed, options=parse_json_options(options), user=user, min_files=1, max_files=2,
    )


@router.post("/crop", response_model=JobCreatedResponse)
async def api_crop_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="crop", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/edit", response_model=JobCreatedResponse)
async def api_edit_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="edit", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/forms", response_model=JobCreatedResponse)
async def api_forms_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="forms", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )

