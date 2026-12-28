"""PDF Security API endpoints: protect, unlock, sign, redact, compare."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import IMAGE_EXTENSIONS, PDF_EXTENSIONS, get_optional_user

router = APIRouter(tags=["PDF Security"])


@router.post("/api/security/protect", response_model=JobCreatedResponse)
async def api_protect_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="protect", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/api/security/unlock", response_model=JobCreatedResponse)
async def api_unlock_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="unlock", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/api/security/sign", response_model=JobCreatedResponse)
async def api_sign_pdf(
    request: Request,
    file: UploadFile = File(...),
    signature_image: Optional[UploadFile] = File(default=None),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    uploads = [file]
    allowed = set(PDF_EXTENSIONS)
    if signature_image and signature_image.filename:
        uploads.append(signature_image)
        allowed |= IMAGE_EXTENSIONS
    return await create_job_with_uploads(
        db=db, request=request, tool="sign", files=uploads,
        allowed_extensions=allowed, options=parse_json_options(options), user=user, min_files=1, max_files=2,
    )


@router.post("/api/security/redact", response_model=JobCreatedResponse)
async def api_redact_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="redact", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/api/pdf/compare", response_model=JobCreatedResponse)
async def api_compare_pdfs(
    request: Request,
    files: List[UploadFile] = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="compare", files=files,
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=2, max_files=2,
    )

