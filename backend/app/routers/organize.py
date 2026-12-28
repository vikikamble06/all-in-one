"""Organize PDF API endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import IMAGE_EXTENSIONS, PDF_EXTENSIONS, get_optional_user

router = APIRouter(prefix="/api/pdf", tags=["Organize PDF"])


@router.post("/merge", response_model=JobCreatedResponse)
async def api_merge_pdfs(
    request: Request,
    files: List[UploadFile] = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="merge",
        files=files,
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=2,
    )


@router.post("/split", response_model=JobCreatedResponse)
async def api_split_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="split",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/remove-pages", response_model=JobCreatedResponse)
async def api_remove_pages(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="remove-pages",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/extract-pages", response_model=JobCreatedResponse)
async def api_extract_pages(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="extract-pages",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/organize", response_model=JobCreatedResponse)
async def api_organize_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="organize",
        files=[file],
        allowed_extensions=PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/scan-to-pdf", response_model=JobCreatedResponse)
async def api_scan_to_pdf(
    request: Request,
    files: List[UploadFile] = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="scan-to-pdf",
        files=files,
        allowed_extensions=IMAGE_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
    )

