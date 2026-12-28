"""Conversion API endpoints: to-pdf, html-to-pdf, pdf-to-jpg, pdf-to-word, pdf-to-excel, pdf-to-powerpoint, pdf-to-pdfa."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.helpers import create_job_with_uploads, create_job_without_uploads, parse_json_options
from app.schemas import JobCreatedResponse
from app.security import ALL_CONVERT_TO_PDF_EXTENSIONS, PDF_EXTENSIONS, get_optional_user

router = APIRouter(prefix="/api/convert", tags=["Conversion"])


@router.post("/word-to-pdf", response_model=JobCreatedResponse)
async def api_word_to_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="word-to-pdf",
        files=[file],
        allowed_extensions={".doc", ".docx"},
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/powerpoint-to-pdf", response_model=JobCreatedResponse)
async def api_powerpoint_to_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="powerpoint-to-pdf",
        files=[file],
        allowed_extensions={".ppt", ".pptx"},
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/excel-to-pdf", response_model=JobCreatedResponse)
async def api_excel_to_pdf(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="excel-to-pdf",
        files=[file],
        allowed_extensions={".xls", ".xlsx"},
        options=parse_json_options(options),
        user=user,
        min_files=1,
        max_files=1,
    )


@router.post("/to-pdf", response_model=JobCreatedResponse)
async def api_convert_to_pdf(
    request: Request,
    files: List[UploadFile] = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db,
        request=request,
        tool="to-pdf",
        files=files,
        allowed_extensions=ALL_CONVERT_TO_PDF_EXTENSIONS,
        options=parse_json_options(options),
        user=user,
        min_files=1,
    )


@router.post("/html-to-pdf", response_model=JobCreatedResponse)
async def api_html_to_pdf(
    request: Request,
    html: Optional[str] = Form(default=""),
    file: Optional[UploadFile] = File(default=None),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    opts = parse_json_options(options)
    if file is not None and file.filename:
        return await create_job_with_uploads(
            db=db,
            request=request,
            tool="to-pdf",
            files=[file],
            allowed_extensions={".html", ".htm"},
            options=opts,
            user=user,
            min_files=1,
            max_files=1,
        )
    if not html or not html.strip():
        raise HTTPException(status_code=400, detail="Please upload an HTML file or paste HTML content.")
    opts["html"] = html
    return create_job_without_uploads(
        db=db,
        request=request,
        tool="html-to-pdf",
        options=opts,
        input_size_bytes=len(html.encode("utf-8")),
        user=user,
    )


@router.post("/pdf-to-jpg", response_model=JobCreatedResponse)
async def api_pdf_to_jpg(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="pdf-to-jpg", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/pdf-to-word", response_model=JobCreatedResponse)
async def api_pdf_to_word(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="pdf-to-word", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/pdf-to-excel", response_model=JobCreatedResponse)
async def api_pdf_to_excel(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="pdf-to-excel", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/pdf-to-powerpoint", response_model=JobCreatedResponse)
async def api_pdf_to_powerpoint(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="pdf-to-powerpoint", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )


@router.post("/pdf-to-pdfa", response_model=JobCreatedResponse)
async def api_pdf_to_pdfa(
    request: Request,
    file: UploadFile = File(...),
    options: Optional[str] = Form(default="{}"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return await create_job_with_uploads(
        db=db, request=request, tool="pdf-to-pdfa", files=[file],
        allowed_extensions=PDF_EXTENSIONS, options=parse_json_options(options), user=user, min_files=1, max_files=1,
    )

