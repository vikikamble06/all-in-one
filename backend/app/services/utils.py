"""Shared processing utilities: binary detection, PDF verification, page range parsing."""

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF


class ProcessingError(Exception):
    """Raised for recoverable, user-facing document processing errors."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def find_binary(*names: str) -> Optional[str]:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    # Check common Windows install locations
    common_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    ]
    for cp in common_paths:
        if os.path.exists(cp):
            base = Path(cp).stem.lower()
            if any(n.lower().startswith(base) for n in names):
                return cp
    return None


def detect_capabilities() -> Dict[str, bool]:
    def _has_module(mod: str) -> bool:
        try:
            __import__(mod)
            return True
        except Exception:
            return False

    ms_apps = {"word": False, "powerpoint": False, "excel": False}
    try:
        from converters.ms_office_engine import detect_ms_office_apps
        ms_apps = detect_ms_office_apps()
    except Exception:
        pass

    return {
        "pymupdf": _has_module("fitz"),
        "pypdf": _has_module("pypdf"),
        "pikepdf": _has_module("pikepdf"),
        "pillow": _has_module("PIL"),
        "img2pdf": _has_module("img2pdf"),
        "pdf2docx": _has_module("pdf2docx"),
        "python_docx": _has_module("docx"),
        "openpyxl": _has_module("openpyxl"),
        "python_pptx": _has_module("pptx"),
        "pdfplumber": _has_module("pdfplumber"),
        "reportlab": _has_module("reportlab"),
        "ghostscript": find_binary("gs", "gswin64c", "gswin32c") is not None,
        "qpdf": find_binary("qpdf") is not None,
        "libreoffice": find_binary("soffice", "libreoffice") is not None,
        "microsoft_word": ms_apps["word"],
        "microsoft_powerpoint": ms_apps["powerpoint"],
        "microsoft_excel": ms_apps["excel"],
        "tesseract": find_binary("tesseract") is not None,
        "ocrmypdf": find_binary("ocrmypdf") is not None,
    }


def parse_page_ranges(range_str: str, total_pages: int) -> List[int]:
    """Parse 1-indexed page ranges like '1-3, 5, 7-9' into sorted/ordered unique 0-indexed page indices."""
    if not range_str or not range_str.strip():
        raise ProcessingError("Please specify at least one page or page range.")
    pages: List[int] = []
    seen = set()
    parts = [p.strip() for p in range_str.split(",") if p.strip()]
    for part in parts:
        match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
        if match:
            start, end = int(match.group(1)), int(match.group(2))
            if start < 1 or end < 1 or start > total_pages or end > total_pages:
                raise ProcessingError(f"Page range '{part}' is out of bounds (document has {total_pages} pages).")
            step = 1 if start <= end else -1
            for p in range(start, end + step, step):
                idx = p - 1
                if idx not in seen:
                    pages.append(idx)
                    seen.add(idx)
        elif re.fullmatch(r"\d+", part):
            p = int(part)
            if p < 1 or p > total_pages:
                raise ProcessingError(f"Page {p} is out of bounds (document has {total_pages} pages).")
            idx = p - 1
            if idx not in seen:
                pages.append(idx)
                seen.add(idx)
        else:
            raise ProcessingError(f"Invalid page range syntax: '{part}'. Use formats like '1-3, 5'.")
    if not pages:
        raise ProcessingError("No valid pages selected.")
    return pages


def parse_range_groups(range_str: str, total_pages: int) -> List[List[int]]:
    """Parse '1-2, 3-4, 5' into separate groups of 0-indexed page lists."""
    if not range_str or not range_str.strip():
        raise ProcessingError("Please provide page range groups (e.g., '1-2, 3-4').")
    groups: List[List[int]] = []
    for part in [p.strip() for p in range_str.split(",") if p.strip()]:
        groups.append(parse_page_ranges(part, total_pages))
    return groups


def open_pdf_checked(path: Path, password: Optional[str] = None) -> fitz.Document:
    """Open a PDF with PyMuPDF and verify it isn't corrupted or locked without password."""
    try:
        doc = fitz.open(str(path))
    except Exception as exc:
        raise ProcessingError(f"Could not read PDF file (it may be corrupted or invalid): {exc}")
    if doc.is_encrypted:
        if not password:
            doc.close()
            raise ProcessingError("This PDF is password-protected. Please provide the password.", status_code=422)
        if not doc.authenticate(password):
            doc.close()
            raise ProcessingError("Incorrect PDF password provided.", status_code=403)
    if doc.page_count == 0:
        doc.close()
        raise ProcessingError("The PDF document contains no pages.")
    return doc


def verify_pdf_output(path: Path) -> Tuple[int, int]:
    """Verify generated PDF opens cleanly and has at least 1 page. Returns (page_count, size_bytes)."""
    if not path.exists() or path.stat().st_size == 0:
        raise ProcessingError("Generated PDF output is missing or empty.", status_code=500)
    try:
        with fitz.open(str(path)) as doc:
            pages = doc.page_count
            if pages < 1:
                raise ProcessingError("Generated PDF has zero pages.", status_code=500)
    except ProcessingError:
        raise
    except Exception as exc:
        raise ProcessingError(f"Generated PDF failed verification: {exc}", status_code=500)
    return pages, path.stat().st_size


def format_bytes(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def run_subprocess_safe(cmd: List[str], timeout: int = 120) -> subprocess.CompletedProcess:
    """Run an external document tool safely with timeout and no shell."""
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )


def guess_output_mime(ext: str) -> str:
    mapping = {
        ".pdf": "application/pdf",
        ".zip": "application/zip",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".tiff": "image/tiff",
        ".tif": "image/tiff",
        ".gif": "image/gif",
        ".md": "text/markdown; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".json": "application/json",
    }
    return mapping.get(ext.lower(), "application/octet-stream")


def hex_to_rgb_norm(hex_color: str) -> Tuple[float, float, float]:
    h = (hex_color or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (0.0, 0.0, 0.0)
    try:
        return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)
    except ValueError:
        return (0.0, 0.0, 0.0)

