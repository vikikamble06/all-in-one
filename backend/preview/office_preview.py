"""DOCX and PPTX real visual preview generator via native Office/LibreOffice -> PDF -> PNG."""

from pathlib import Path
from typing import Any, Dict, Optional

from converters.office_converter import convert_office_to_pdf
from preview.pdf_preview import get_pdf_preview_metadata, render_pdf_page_png


def ensure_preview_pdf(office_path: Path, cache_dir: Path) -> Optional[Path]:
    """Render DOCX/PPTX to a cached preview PDF using the native Office/LibreOffice renderer."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_pdf = cache_dir / f"{office_path.stem}.pdf"
    if cached_pdf.exists() and cached_pdf.stat().st_size > 0:
        return cached_pdf
    try:
        res = convert_office_to_pdf(office_path, cache_dir, options={"original_filename": office_path.name})
        out_p: Path = res["output_path"]
        return out_p if out_p.exists() else None
    except Exception:
        return None


def get_office_preview_metadata(office_path: Path, cache_dir: Path) -> Dict[str, Any]:
    pdf_p = ensure_preview_pdf(office_path, cache_dir)
    if pdf_p:
        meta = get_pdf_preview_metadata(pdf_p)
        meta["format"] = office_path.suffix.lower().lstrip(".")
        return meta
    return {
        "format": office_path.suffix.lower().lstrip("."),
        "preview_type": "unavailable",
        "page_count": 0,
        "pages": [],
        "message": "Install LibreOffice or Microsoft Office to generate visual page previews for this Office file.",
    }


def render_office_page_png(office_path: Path, cache_dir: Path, page_num: int, dpi: int = 120) -> Optional[bytes]:
    pdf_p = ensure_preview_pdf(office_path, cache_dir)
    if not pdf_p:
        return None
    return render_pdf_page_png(pdf_p, page_num, dpi=dpi)

