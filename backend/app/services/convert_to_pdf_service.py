"""Convert-to-PDF service: Images, Word, PowerPoint, Excel, and HTML to PDF."""

import html
import io
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
import img2pdf
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER, LEGAL, landscape, portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.services.utils import (
    ProcessingError,
    find_binary,
    run_subprocess_safe,
    verify_pdf_output,
)

ProgressFn = Optional[Callable[[int, str], None]]

PAGE_SIZE_MAP = {
    "a4": A4,
    "letter": LETTER,
    "legal": LEGAL,
}


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def images_to_pdf(
    input_paths: List[Path],
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if not input_paths:
        raise ProcessingError("Please upload at least one image.")

    page_size_key = str(options.get("page_size", "a4")).lower()  # a4 | letter | legal | fit
    orientation = str(options.get("orientation", "portrait")).lower()  # portrait | landscape | auto
    margin_mm = max(0.0, min(40.0, float(options.get("margin_mm", 10))))
    quality = max(20, min(100, int(options.get("quality", 88))))

    out_name = "images.pdf"
    out_path = output_dir / out_name
    total = len(input_paths)

    if page_size_key == "fit" and margin_mm == 0:
        img_bytes_list: List[bytes] = []
        for idx, p in enumerate(input_paths):
            _emit(progress, 10 + int((idx / total) * 70), f"Preparing image {idx + 1}/{total}...")
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im)
                if im.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    rgba = im.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    im = bg
                elif im.mode != "RGB":
                    im = im.convert("RGB")
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=quality, optimize=True)
                img_bytes_list.append(buf.getvalue())
        out_path.write_bytes(img2pdf.convert(img_bytes_list))
    else:
        base_size = PAGE_SIZE_MAP.get(page_size_key, A4)
        margin_pt = margin_mm * 72.0 / 25.4
        doc = fitz.open()
        for idx, p in enumerate(input_paths):
            _emit(progress, 10 + int((idx / total) * 70), f"Adding image {idx + 1}/{total}...")
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im)
                if im.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    rgba = im.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    im = bg
                elif im.mode != "RGB":
                    im = im.convert("RGB")
                iw, ih = im.size
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=quality, optimize=True)
                img_stream = buf.getvalue()

            if page_size_key == "fit":
                pw, ph = float(iw), float(ih)
            else:
                w, h = base_size
                if orientation == "landscape" or (orientation == "auto" and iw > ih):
                    pw, ph = max(w, h), min(w, h)
                else:
                    pw, ph = min(w, h), max(w, h)

            page = doc.new_page(width=pw, height=ph)
            avail_w = max(10.0, pw - 2 * margin_pt)
            avail_h = max(10.0, ph - 2 * margin_pt)
            scale = min(avail_w / iw, avail_h / ih)
            draw_w, draw_h = iw * scale, ih * scale
            x0 = (pw - draw_w) / 2.0
            y0 = (ph - draw_h) / 2.0
            page.insert_image(fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h), stream=img_stream)

        doc.save(str(out_path), garbage=3, deflate=True)
        doc.close()

    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {"image_count": total, "total_pages": pages, "output_size_bytes": size_bytes},
    }


def office_to_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Delegate Office-to-PDF conversion strictly to native rendering engines (LibreOffice / licensed MS Office).
    Never reconstructs visual layout using python-docx, python-pptx, or openpyxl."""
    from converters.office_converter import convert_office_to_pdf

    try:
        return convert_office_to_pdf(input_path, output_dir, options=options, progress=progress)
    except ValueError as exc:
        raise ProcessingError(str(exc), status_code=400)
    except NotImplementedError as exc:
        raise ProcessingError(str(exc), status_code=501)
    except RuntimeError as exc:
        raise ProcessingError(str(exc), status_code=500)


def _sanitize_html(raw_html: str) -> str:
    """Strip unsafe tags and external resource references before rendering HTML to PDF."""
    cleaned = re.sub(r"<\s*(script|iframe|object|embed|form|link)[^>]*>.*?<\s*/\s*\1\s*>", "", raw_html, flags=re.I | re.S)
    cleaned = re.sub(r"<\s*(script|iframe|object|embed|link)[^>]*/?>", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\son\w+\s*=\s*(['\"]).*?\1", "", cleaned, flags=re.I)
    # Block external URLs in src/href/url() to prevent SSRF
    cleaned = re.sub(r"(src|href)\s*=\s*(['\"])https?://.*?\2", r'\1=""', cleaned, flags=re.I)
    cleaned = re.sub(r"url\(\s*['\"]?https?://[^)]+\)", "none", cleaned, flags=re.I)
    return cleaned


def html_to_pdf(
    html_content: str,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if not html_content or not html_content.strip():
        raise ProcessingError("HTML content is empty.")

    _emit(progress, 25, "Sanitizing HTML and blocking external resources...")
    safe_html = _sanitize_html(html_content)
    warnings = ["External scripts, frames, and remote HTTP resources were stripped for security."]

    out_name = "html_document.pdf"
    out_path = output_dir / out_name
    page_sz = PAGE_SIZE_MAP.get(str(options.get("page_size", "a4")).lower(), A4)
    if str(options.get("orientation", "portrait")).lower() == "landscape":
        page_sz = landscape(page_sz)

    _emit(progress, 55, "Rendering HTML to PDF...")
    mediabox = fitz.Rect(0, 0, page_sz[0], page_sz[1])
    margin = float(options.get("margin_mm", 12)) * 72.0 / 25.4
    where = fitz.Rect(margin, margin, page_sz[0] - margin, page_sz[1] - margin)

    story = fitz.Story(html=safe_html)
    writer = fitz.DocumentWriter(str(out_path))
    more = 1
    guard = 0
    while more and guard < 200:
        guard += 1
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()

    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {"engine": "pymupdf_story", "total_pages": pages, "output_size_bytes": size_bytes},
    }

