"""Post-conversion PDF validation comparing source Office document text/counts against generated PDF."""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import fitz
import numpy as np


def _tokenize(text: str) -> Set[str]:
    return {w.lower() for w in re.findall(r"\b[a-zA-Z0-9]{3,}\b", text or "")}


def _extract_source_info(input_path: Path) -> Dict[str, Any]:
    """Read-only source text & expected page/slide count inspection (does not modify or render)."""
    ext = input_path.suffix.lower()
    info: Dict[str, Any] = {"text": "", "expected_pages": None, "slide_dimensions": None}
    try:
        if ext == ".pptx":
            from pptx import Presentation

            prs = Presentation(str(input_path))
            info["expected_pages"] = len(prs.slides)
            info["slide_dimensions"] = (round(prs.slide_width.pt, 1), round(prs.slide_height.pt, 1))
            chunks: List[str] = []
            for slide in prs.slides:
                for sh in slide.shapes:
                    if sh.has_text_frame:
                        chunks.append(sh.text_frame.text)
                    elif sh.has_table:
                        for row in sh.table.rows:
                            for cell in row.cells:
                                chunks.append(cell.text)
            info["text"] = "\n".join(chunks)
        elif ext == ".docx":
            from docx import Document

            doc = Document(str(input_path))
            chunks = [p.text for p in doc.paragraphs]
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        chunks.append(cell.text)
            info["text"] = "\n".join(chunks)
        elif ext == ".xlsx":
            import openpyxl

            wb = openpyxl.load_workbook(str(input_path), read_only=True, data_only=True)
            chunks = []
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    for v in row:
                        if v is not None:
                            chunks.append(str(v))
            wb.close()
            info["text"] = "\n".join(chunks)
    except Exception:
        pass
    return info


def validate_converted_pdf(input_path: Path, pdf_path: Path) -> Dict[str, Any]:
    """Validate existence, integrity, page count, dimensions, blank pages, and text retention."""
    result: Dict[str, Any] = {
        "valid": False,
        "page_count": 0,
        "expected_pages": None,
        "size_bytes": 0,
        "dimensions": [],
        "blank_pages": [],
        "text_coverage_percent": None,
        "warnings": [],
        "error": None,
    }

    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        result["error"] = "Converted PDF is missing or empty."
        return result

    result["size_bytes"] = pdf_path.stat().st_size
    src_info = _extract_source_info(input_path)
    result["expected_pages"] = src_info["expected_pages"]

    try:
        with fitz.open(str(pdf_path)) as doc:
            pages = doc.page_count
            result["page_count"] = pages
            if pages < 1:
                result["error"] = "Converted PDF has 0 pages."
                return result

            pdf_text_parts: List[str] = []
            blank_pages: List[int] = []
            dims: List[str] = []

            for i in range(pages):
                pg = doc[i]
                r = pg.rect
                dims.append(f"{round(r.width, 1)}x{round(r.height, 1)} pt")
                pdf_text_parts.append(pg.get_text("text"))

                # Detect unexpected blank pages (no text AND completely uniform white pixels)
                if not pg.get_text("text").strip() and len(pg.get_images()) == 0:
                    pix = pg.get_pixmap(dpi=24, colorspace=fitz.csGRAY, alpha=False)
                    arr = np.frombuffer(pix.samples, dtype=np.uint8)
                    if arr.size > 0 and float(arr.std()) < 1.0:
                        blank_pages.append(i + 1)

            result["dimensions"] = dims[:10]
            result["blank_pages"] = blank_pages
            if blank_pages:
                result["warnings"].append(f"Detected blank page(s) in output PDF: {blank_pages}")

            # Verify slide count & aspect ratio for PowerPoint
            if src_info["expected_pages"] is not None and pages != src_info["expected_pages"]:
                result["warnings"].append(
                    f"Page count differs from source slide count (expected {src_info['expected_pages']}, got {pages})."
                )
            if src_info["slide_dimensions"]:
                sw, sh = src_info["slide_dimensions"]
                first = doc[0].rect
                if abs(first.width - sw) > 5 or abs(first.height - sh) > 5:
                    result["warnings"].append(
                        f"Output page size ({first.width:.1f}x{first.height:.1f} pt) differs slightly from source slide size ({sw:.1f}x{sh:.1f} pt)."
                    )

            # Verify source text retention (word overlap check)
            src_tokens = _tokenize(src_info["text"])
            if src_tokens:
                pdf_tokens = _tokenize("\n".join(pdf_text_parts))
                matched = len(src_tokens & pdf_tokens)
                coverage = round((matched / len(src_tokens)) * 100.0, 1)
                result["text_coverage_percent"] = coverage
                if coverage < 85.0:
                    result["warnings"].append(
                        f"Text retention check found {coverage}% of source words in converted PDF. Please inspect visually for missing content or image-embedded text."
                    )
    except Exception as exc:
        result["error"] = f"Converted PDF failed integrity verification: {exc}"
        return result

    result["valid"] = True
    return result

