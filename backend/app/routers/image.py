"""Advanced Image Utilities API endpoints: compress, convert, resize, crop, extract from PDF."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import IMAGE_EXTENSIONS, PDF_EXTENSIONS, get_optional_user

router = APIRouter(prefix="/api/image", tags=["Image Utilities"])


@router.post("/compress", response_model=JobCreatedResponse)
async def api_compress_image(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="image-compress", files=[file],
        allowed_extensions=IMAGE_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/convert", response_model=JobCreatedResponse)
async def api_convert_image(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="image-convert", files=[file],
        allowed_extensions=IMAGE_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/resize", response_model=JobCreatedResponse)
async def api_resize_image(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="image-resize", files=[file],
        allowed_extensions=IMAGE_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/crop", response_model=JobCreatedResponse)
async def api_crop_image(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="image-crop", files=[file],
        allowed_extensions=IMAGE_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/extract-from-pdf", response_model=JobCreatedResponse)
async def api_extract_images_from_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="extract-images", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )

