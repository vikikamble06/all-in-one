"""Real PDF page image preview renderer."""

from pathlib import Path
from typing import Any, Dict

import fitz


def get_pdf_preview_metadata(pdf_path: Path) -> Dict[str, Any]:
    with fitz.open(str(pdf_path)) as doc:
        pages = [
            {"page": i + 1, "width": round(pg.rect.width, 1), "height": round(pg.rect.height, 1)}
            for i, pg in enumerate(doc)
        ]
        return {"format": "pdf", "preview_type": "pages", "page_count": doc.page_count, "pages": pages}


def render_pdf_page_png(pdf_path: Path, page_num: int, dpi: int = 120) -> bytes:
    with fitz.open(str(pdf_path)) as doc:
        idx = max(0, min(doc.page_count - 1, page_num - 1))
        pix = doc[idx].get_pixmap(dpi=max(60, min(200, dpi)), alpha=False)
        return pix.tobytes("png")

