"""Diagnostic visual similarity check between rendered source and output PDF pages."""

from pathlib import Path
from typing import Any, Dict, List

import fitz
import numpy as np
from PIL import Image


def compare_pdfs_visually(source_pdf: Path, rendered_pdf: Path, max_pages: int = 10) -> Dict[str, Any]:
    """Return per-page diagnostic similarity scores (0-100%, estimate only)."""
    scores: List[Dict[str, Any]] = []
    try:
        with fitz.open(str(source_pdf)) as da, fitz.open(str(rendered_pdf)) as db:
            count = min(da.page_count, db.page_count, max_pages)
            for idx in range(count):
                pa = da[idx].get_pixmap(dpi=60, colorspace=fitz.csGRAY, alpha=False)
                pb = db[idx].get_pixmap(dpi=60, colorspace=fitz.csGRAY, alpha=False)
                ia = Image.frombytes("L", (pa.width, pa.height), pa.samples)
                ib = Image.frombytes("L", (pb.width, pb.height), pb.samples)
                if ia.size != ib.size:
                    ib = ib.resize(ia.size, Image.Resampling.BILINEAR)
                aa = np.asarray(ia, dtype=np.float32)
                ab = np.asarray(ib, dtype=np.float32)
                mae = float(np.mean(np.abs(aa - ab)))
                sim = round(max(0.0, 100.0 - (mae / 255.0) * 100.0), 1)
                scores.append({"page": idx + 1, "similarity_percent": sim})
    except Exception:
        return {"average_similarity_percent": None, "pages": []}

    avg = round(sum(s["similarity_percent"] for s in scores) / max(1, len(scores)), 1) if scores else None
    return {"average_similarity_percent": avg, "pages": scores}

