"""Optional OCR fallback analyzer for scanned/image-only PDF pages."""

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional

import fitz


def is_tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_page_to_blocks(page: fitz.Page, language: str = "eng") -> Optional[Dict[str, Any]]:
    """Run Tesseract on a scanned page if installed and return text blocks with coordinates."""
    tess = shutil.which("tesseract")
    if not tess:
        return None

    with tempfile.TemporaryDirectory(prefix="ocr_pg_") as tmp:
        img_path = Path(tmp) / "page.png"
        pdf_base = Path(tmp) / "out"
        pix = page.get_pixmap(dpi=200, alpha=False)
        pix.save(str(img_path))
        proc = subprocess.run(
            [tess, str(img_path), str(pdf_base), "-l", language, "pdf"],
            capture_output=True, text=True, timeout=60, shell=False, check=False,
        )
        out_pdf = Path(f"{pdf_base}.pdf")
        if proc.returncode != 0 or not out_pdf.exists():
            return None
        with fitz.open(str(out_pdf)) as odoc:
            txt = odoc[0].get_text("text").strip()
            if not txt:
                return None
            return {
                "bbox": [36.0, 36.0, float(page.rect.width - 36.0), float(page.rect.height - 36.0)],
                "text": txt,
                "lines": [{"text": ln, "spans": [{"text": ln, "font": "Helvetica", "size": 11.0, "color": "#111827", "bold": False, "italic": False, "underline": False}]} for ln in txt.splitlines() if ln.strip()],
                "alignment": "left",
                "is_heading": False,
                "heading_level": 0,
                "source": "ocr_tesseract",
            }

