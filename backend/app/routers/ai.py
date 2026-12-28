"""AI PDF Intelligence API endpoints: summarize, translate, to-markdown."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import PDF_EXTENSIONS, get_optional_user

router = APIRouter(prefix="/api/ai", tags=["PDF Intelligence"])


@router.post("/summarize", response_model=JobCreatedResponse)
async def api_summarize_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="summarize", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/translate", response_model=JobCreatedResponse)
async def api_translate_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="translate", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/to-markdown", response_model=JobCreatedResponse)
async def api_pdf_to_markdown(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="to-markdown", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )

