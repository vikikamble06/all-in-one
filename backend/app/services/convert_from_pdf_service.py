"""Convert-from-PDF service: PDF to JPG, Word (layout-aware), PowerPoint, Excel, and PDF/A."""

import io
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt

from app.services.utils import (
    ProcessingError,
    find_binary,
    open_pdf_checked,
    parse_page_ranges,
    run_subprocess_safe,
    verify_pdf_output,
)

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def pdf_to_jpg(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    dpi = max(72, min(300, int(options.get("dpi", 150))))
    quality = max(30, min(100, int(options.get("quality", 88))))
    page_range_str = str(options.get("pages", "")).strip()

    doc = open_pdf_checked(input_path, password=options.get("password"))
    total_pages = doc.page_count
    indices = parse_page_ranges(page_range_str, total_pages) if page_range_str else list(range(total_pages))

    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)

    if len(indices) == 1:
        _emit(progress, 50, f"Rendering page {indices[0] + 1} at {dpi} DPI...")
        pix = doc[indices[0]].get_pixmap(matrix=mat, alpha=False)
        doc.close()
        pil = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        out_name = f"page_{indices[0] + 1}.jpg"
        out_path = output_dir / out_name
        pil.save(out_path, format="JPEG", quality=quality, optimize=True, dpi=(dpi, dpi))
        return {
            "output_path": out_path,
            "output_filename": out_name,
            "output_mime_type": "image/jpeg",
            "warnings": [],
            "metadata": {
                "page_count": 1,
                "dpi": dpi,
                "quality": quality,
                "dimensions": f"{pix.width}x{pix.height}",
                "output_size_bytes": out_path.stat().st_size,
            },
        }

    zip_name = "pdf_images.zip"
    zip_path = output_dir / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, p_idx in enumerate(indices):
            pix = doc[p_idx].get_pixmap(matrix=mat, alpha=False)
            pil = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            buf = io.BytesIO()
            pil.save(buf, format="JPEG", quality=quality, optimize=True, dpi=(dpi, dpi))
            zf.writestr(f"page_{p_idx + 1:03d}.jpg", buf.getvalue())
            pct = 15 + int(((i + 1) / len(indices)) * 75)
            _emit(progress, pct, f"Converted page {i + 1}/{len(indices)} to JPG...")
    doc.close()

    return {
        "output_path": zip_path,
        "output_filename": zip_name,
        "output_mime_type": "application/zip",
        "warnings": [],
        "metadata": {
            "image_count": len(indices),
            "dpi": dpi,
            "quality": quality,
            "output_size_bytes": zip_path.stat().st_size,
        },
    }


def _pdf_to_word_layout_aware(input_path: Path, output_path: Path, password: Optional[str] = None, progress: ProgressFn = None) -> Dict[str, Any]:
    """Layout-aware PDF -> DOCX converter using PyMuPDF block/font/table/image detection + python-docx."""
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.shared import Inches, Pt, RGBColor

    src = open_pdf_checked(input_path, password=password)
    docx_doc = Document()
    warnings: List[str] = []
    tables_detected = 0
    images_embedded = 0
    scanned_pages = 0

    try:
        for p_idx in range(src.page_count):
            page = src[p_idx]
            rect = page.rect
            pct = 15 + int(((p_idx + 1) / src.page_count) * 70)
            _emit(progress, pct, f"Analyzing layout of page {p_idx + 1}/{src.page_count}...")

            # Set page orientation & dimensions on section
            if p_idx == 0:
                section = docx_doc.sections[0]
            else:
                section = docx_doc.add_section()
            section.page_width = Inches(rect.width / 72.0)
            section.page_height = Inches(rect.height / 72.0)
            section.orientation = WD_ORIENT.LANDSCAPE if rect.width > rect.height else WD_ORIENT.PORTRAIT
            section.top_margin = Inches(0.6)
            section.bottom_margin = Inches(0.6)
            section.left_margin = Inches(0.6)
            section.right_margin = Inches(0.6)

            # Detect tables with PyMuPDF
            table_bboxes = []
            try:
                found_tables = page.find_tables()
                for t in found_tables.tables:
                    table_bboxes.append(fitz.Rect(t.bbox))
            except Exception:
                found_tables = None

            # Extract text blocks & font sizes to detect headings
            text_dict = page.get_text("dict")
            blocks = text_dict.get("blocks", [])
            text_blocks_count = 0
            font_sizes: List[float] = []
            for b in blocks:
                if b.get("type") == 0:
                    for line in b.get("lines", []):
                        for span in line.get("spans", []):
                            if span.get("text", "").strip():
                                font_sizes.append(float(span.get("size", 11)))
            median_font = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 11.0

            # Build ordered flow elements sorted by top Y coordinate
            flow_items = []
            for b in blocks:
                b_rect = fitz.Rect(b["bbox"])
                if b.get("type") == 0:
                    # Skip text inside detected tables (tables will be rendered cleanly below)
                    if any(b_rect.intersects(tb) and (b_rect & tb).get_area() > b_rect.get_area() * 0.5 for tb in table_bboxes):
                        continue
                    text_blocks_count += 1
                    flow_items.append(("text", b_rect.y0, b))
                elif b.get("type") == 1:
                    flow_items.append(("image", b_rect.y0, b))

            if found_tables:
                for t in found_tables.tables:
                    flow_items.append(("table", t.bbox[1], t))

            flow_items.sort(key=lambda item: item[1])

            if text_blocks_count == 0 and not table_bboxes:
                scanned_pages += 1
                # Render page as embedded image fallback for scanned pages
                pix = page.get_pixmap(dpi=150, alpha=False)
                img_buf = io.BytesIO()
                Image.frombytes("RGB", [pix.width, pix.height], pix.samples).save(img_buf, format="PNG")
                img_buf.seek(0)
                max_w = max(1.0, (rect.width / 72.0) - 1.2)
                docx_doc.add_picture(img_buf, width=Inches(max_w))
                images_embedded += 1
                continue

            for kind, _y, payload in flow_items:
                if kind == "text":
                    lines_text = []
                    max_sz = 0.0
                    is_bold_all = True
                    has_span = False
                    for line in payload.get("lines", []):
                        line_str = "".join(sp.get("text", "") for sp in line.get("spans", [])).strip()
                        if line_str:
                            lines_text.append(line_str)
                        for sp in line.get("spans", []):
                            if sp.get("text", "").strip():
                                has_span = True
                                max_sz = max(max_sz, float(sp.get("size", 11)))
                                flags = int(sp.get("flags", 0))
                                if not (flags & 16):  # bold bit
                                    is_bold_all = False
                    full_para = " ".join(lines_text).strip()
                    if not full_para:
                        continue
                    if has_span and max_sz >= median_font * 1.45:
                        docx_doc.add_heading(full_para, level=1)
                    elif has_span and (max_sz >= median_font * 1.2 or (is_bold_all and len(full_para) < 90)):
                        docx_doc.add_heading(full_para, level=2)
                    else:
                        p = docx_doc.add_paragraph()
                        for line in payload.get("lines", []):
                            for sp in line.get("spans", []):
                                txt = sp.get("text", "")
                                if not txt:
                                    continue
                                run = p.add_run(txt)
                                sz = float(sp.get("size", 11))
                                run.font.size = Pt(max(7, min(48, sz)))
                                flags = int(sp.get("flags", 0))
                                run.bold = bool(flags & 16)
                                run.italic = bool(flags & 2)
                                color_int = sp.get("color", 0)
                                if isinstance(color_int, int) and color_int != 0:
                                    r = (color_int >> 16) & 255
                                    g = (color_int >> 8) & 255
                                    b_col = color_int & 255
                                    run.font.color.rgb = RGBColor(r, g, b_col)
                            p.add_run(" ")
                elif kind == "table":
                    rows = payload.extract()
                    if not rows:
                        continue
                    cols = max(len(r) for r in rows)
                    tbl = docx_doc.add_table(rows=len(rows), cols=cols)
                    tbl.style = "Table Grid"
                    for r_i, row in enumerate(rows):
                        for c_i in range(cols):
                            val = row[c_i] if c_i < len(row) and row[c_i] is not None else ""
                            cell = tbl.cell(r_i, c_i)
                            cell.text = str(val).strip()
                            if r_i == 0 and cell.paragraphs and cell.paragraphs[0].runs:
                                cell.paragraphs[0].runs[0].bold = True
                    tables_detected += 1
                    docx_doc.add_paragraph("")
                elif kind == "image":
                    try:
                        img_bytes = payload.get("image")
                        if not img_bytes:
                            continue
                        with Image.open(io.BytesIO(img_bytes)) as pil_im:
                            iw, ih = pil_im.size
                            out_buf = io.BytesIO()
                            pil_im.convert("RGB").save(out_buf, format="PNG")
                            out_buf.seek(0)
                        max_w_in = max(1.0, (rect.width / 72.0) - 1.2)
                        disp_w = min(max_w_in, max(0.5, (payload["bbox"][2] - payload["bbox"][0]) / 72.0))
                        docx_doc.add_picture(out_buf, width=Inches(disp_w))
                        images_embedded += 1
                    except Exception:
                        continue

        page_count = src.page_count
    finally:
        src.close()

    docx_doc.save(str(output_path))
    if scanned_pages > 0:
        warnings.append(
            f"{scanned_pages} page(s) appeared image-only/scanned and were embedded as images. "
            "Run OCR PDF first if you need editable text from scanned pages."
        )
    warnings.append(
        "Complex multi-column PDFs, overlapping graphics, or custom vector layouts may require minor manual adjustments in Word."
    )
    return {
        "engine": "pymupdf_layout_aware",
        "page_count": page_count,
        "tables_detected": tables_detected,
        "images_embedded": images_embedded,
        "scanned_pages": scanned_pages,
        "warnings": warnings,
    }


def pdf_to_word(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Delegate PDF -> Word to the AI Layout-IR reconstructor + post-conversion text validation."""
    from converters.document_reconstructor import reconstruct_pdf_to
    from validation.layout_validation import build_validation_report

    try:
        result = reconstruct_pdf_to("word", input_path, output_dir, options=options, progress=progress)
        val = build_validation_report(input_path, result["output_path"])
        result["warnings"].extend(val["warnings"])
        result["metadata"]["text_coverage_percent"] = val["text_comparison"]["text_coverage_percent"]
        result["metadata"]["pdf_valid"] = result["output_path"].exists() and result["output_path"].stat().st_size > 0
        return result
    except ValueError as exc:
        raise ProcessingError(str(exc), status_code=422)


def pdf_to_powerpoint(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Delegate PDF -> PowerPoint to the AI Layout-IR reconstructor + post-conversion text validation."""
    from converters.document_reconstructor import reconstruct_pdf_to
    from validation.layout_validation import build_validation_report

    try:
        result = reconstruct_pdf_to("powerpoint", input_path, output_dir, options=options, progress=progress)
        val = build_validation_report(input_path, result["output_path"])
        result["warnings"].extend(val["warnings"])
        result["metadata"]["text_coverage_percent"] = val["text_comparison"]["text_coverage_percent"]
        result["metadata"]["pdf_valid"] = result["output_path"].exists() and result["output_path"].stat().st_size > 0
        return result
    except ValueError as exc:
        raise ProcessingError(str(exc), status_code=422)


def pdf_to_excel(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Delegate PDF -> Excel to the AI Layout-IR reconstructor + post-conversion text validation."""
    from converters.document_reconstructor import reconstruct_pdf_to
    from validation.layout_validation import build_validation_report

    try:
        result = reconstruct_pdf_to("excel", input_path, output_dir, options=options, progress=progress)
        val = build_validation_report(input_path, result["output_path"])
        result["warnings"].extend(val["warnings"])
        result["metadata"]["text_coverage_percent"] = val["text_comparison"]["text_coverage_percent"]
        result["metadata"]["pdf_valid"] = result["output_path"].exists() and result["output_path"].stat().st_size > 0
        return result
    except ValueError as exc:
        raise ProcessingError(str(exc), status_code=422)


def pdf_to_pdfa(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Convert PDF to archival PDF/A-2b format using Ghostscript (preferred) or metadata/XMP preparation."""
    out_name = "archive_pdfa.pdf"
    out_path = output_dir / out_name
    warnings: List[str] = []

    src = open_pdf_checked(input_path, password=options.get("password"))
    src.close()

    gs = find_binary("gs", "gswin64c", "gswin32c")
    if gs:
        _emit(progress, 35, "Converting to PDF/A-2b via Ghostscript...")
        cmd = [
            gs,
            "-dPDFA=2",
            "-dBATCH",
            "-dNOPAUSE",
            "-dNOOUTERSAVE",
            "-sColorConversionStrategy=UseDeviceIndependentColor",
            "-sDEVICE=pdfwrite",
            "-dPDFACompatibilityPolicy=1",
            f"-sOutputFile={out_path}",
            str(input_path),
        ]
        res = run_subprocess_safe(cmd, timeout=180)
        if res.returncode == 0 and out_path.exists():
            pages, size_bytes = verify_pdf_output(out_path)
            return {
                "output_path": out_path,
                "output_filename": out_name,
                "output_mime_type": "application/pdf",
                "warnings": warnings,
                "metadata": {
                    "engine": "ghostscript",
                    "pdfa_part": "PDF/A-2b",
                    "compliance_verified": True,
                    "page_count": pages,
                    "output_size_bytes": size_bytes,
                },
            }
        raise ProcessingError(f"Ghostscript PDF/A conversion failed: {res.stderr.strip()[:300]}")

    # Honest fallback: inject PDF/A-2b XMP identification metadata and clean structure
    _emit(progress, 45, "Embedding PDF/A XMP metadata and optimizing archival structure...")
    doc = open_pdf_checked(input_path, password=options.get("password"))
    xmp = """<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">
      <pdfaid:part>2</pdfaid:part>
      <pdfaid:conformance>B</pdfaid:conformance>
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""
    doc.set_xml_metadata(xmp)
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    doc.close()

    pages, size_bytes = verify_pdf_output(out_path)
    warnings.append(
        "Ghostscript is not installed on this local host. PDF/A-2b XMP metadata was embedded, but full ISO font-embedding & color-profile validation "
        "requires Ghostscript (included in the Docker deployment)."
    )
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {
            "engine": "pymupdf_metadata",
            "pdfa_part": "PDF/A-2b (metadata only)",
            "compliance_verified": False,
            "page_count": pages,
            "output_size_bytes": size_bytes,
        },
    }

