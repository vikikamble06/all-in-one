"""Central AI Document Intelligence Engine producing a rich per-page intermediate representation (IR)."""

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz

from ai.confidence_scoring import score_page_analysis
from ai.layout_detector import detect_alignment, detect_columns, detect_shapes_and_background
from ai.ocr_analyzer import ocr_page_to_blocks
from ai.structure_extractor import extract_page_tables
from ai.vision_analyzer import analyze_page_with_vision

ProgressFn = Optional[Callable[[int, str], None]]


def _int_color_to_hex(color_int: Any) -> str:
    if not isinstance(color_int, int):
        return "#111827"
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    return f"#{r:02X}{g:02X}{b:02X}"


def _clean_font_name(raw_name: str) -> str:
    name = (raw_name or "Calibri").split("+")[-1]
    name = name.split(",")[0].split("-")[0].strip()
    return name or "Calibri"


def analyze_pdf_document(
    input_path: Path,
    password: Optional[str] = None,
    use_vision: bool = True,
    ocr_language: str = "eng",
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Analyze every page of a PDF into a structured IR containing coordinates, fonts, colors,
    tables, images, shapes, headers/footers, alignments, columns, and confidence scores."""
    doc = fitz.open(str(input_path))
    if doc.is_encrypted:
        if not password or not doc.authenticate(password):
            doc.close()
            raise ValueError("PDF is password-protected; please provide the correct password.")

    pages_ir: List[Dict[str, Any]] = []
    warnings: List[str] = []
    total_pages = doc.page_count

    try:
        for p_idx in range(total_pages):
            if progress:
                progress(10 + int((p_idx / max(1, total_pages)) * 45), f"Analyzing page {p_idx + 1}/{total_pages} layout...")

            page = doc[p_idx]
            pw, ph = float(page.rect.width), float(page.rect.height)

            # 1. Vector shapes, lines, background color
            geom = detect_shapes_and_background(page)
            shapes = geom["shapes"]
            lines = geom["lines"]

            # 2. Structured tables with cell styles, fills, dimensions
            tables = extract_page_tables(page, shapes)
            table_rects = [fitz.Rect(*t["bbox"]) for t in tables]

            # 3. Text blocks & images with exact coordinates, fonts, colors, bold/italic/underline
            tdict = page.get_text("dict")
            raw_blocks = tdict.get("blocks", [])

            font_sizes: List[float] = []
            for b in raw_blocks:
                if b.get("type") == 0:
                    for ln in b.get("lines", []):
                        for sp in ln.get("spans", []):
                            if sp.get("text", "").strip():
                                font_sizes.append(float(sp.get("size", 11.0)))
            median_font = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 11.0

            text_blocks: List[Dict[str, Any]] = []
            images_ir: List[Dict[str, Any]] = []
            headers: List[Dict[str, Any]] = []
            footers: List[Dict[str, Any]] = []

            for b in raw_blocks:
                bx0, by0, bx1, by1 = [float(v) for v in b["bbox"]]
                brect = fitz.Rect(bx0, by0, bx1, by1)

                if b.get("type") == 0:
                    # Skip text strictly inside extracted table regions
                    if any(brect.intersects(tr) and (brect & tr).get_area() > brect.get_area() * 0.55 for tr in table_rects):
                        continue

                    lines_ir = []
                    max_sz = 0.0
                    all_bold = True
                    has_text = False
                    plain_lines = []

                    for ln in b.get("lines", []):
                        spans_ir = []
                        ln_text = ""
                        for sp in ln.get("spans", []):
                            txt = sp.get("text", "")
                            if not txt:
                                continue
                            sz = round(float(sp.get("size", 11.0)), 1)
                            flags = int(sp.get("flags", 0))
                            is_bold = bool(flags & 16)
                            is_italic = bool(flags & 2)
                            is_sup = bool(flags & 1)
                            if txt.strip():
                                has_text = True
                                max_sz = max(max_sz, sz)
                                if not is_bold:
                                    all_bold = False
                            ln_text += txt
                            spans_ir.append({
                                "text": txt,
                                "font": _clean_font_name(sp.get("font", "")),
                                "size": sz,
                                "color": _int_color_to_hex(sp.get("color", 0)),
                                "bold": is_bold,
                                "italic": is_italic,
                                "underline": False,
                                "superscript": is_sup,
                            })
                        if spans_ir:
                            lines_ir.append({"bbox": [float(v) for v in ln["bbox"]], "text": ln_text, "spans": spans_ir})
                            plain_lines.append(ln_text.strip())

                    if not has_text:
                        continue

                    full_text = " ".join(l for l in plain_lines if l).strip()
                    align = detect_alignment([bx0, by0, bx1, by1], pw)
                    is_heading = False
                    heading_level = 0
                    if max_sz >= median_font * 1.45 and len(full_text) < 160:
                        is_heading, heading_level = True, 1
                    elif (max_sz >= median_font * 1.18 or (all_bold and len(full_text) < 100)) and len(full_text) < 140:
                        is_heading, heading_level = True, 2

                    is_bullet = full_text.startswith(("•", "▪", "◦", "– ", "- ", "* "))
                    block_obj = {
                        "bbox": [bx0, by0, bx1, by1],
                        "text": full_text,
                        "lines": lines_ir,
                        "alignment": align,
                        "is_heading": is_heading,
                        "heading_level": heading_level,
                        "is_bullet": is_bullet,
                        "max_font_size": max_sz,
                        "source": "pdf_native",
                    }

                    # Classify headers / footers conservatively
                    if by1 <= ph * 0.085 and len(full_text) < 140 and total_pages >= 2:
                        headers.append(block_obj)
                    elif by0 >= ph * 0.915 and len(full_text) < 140 and total_pages >= 2:
                        footers.append(block_obj)
                    else:
                        text_blocks.append(block_obj)

                elif b.get("type") == 1 and b.get("image"):
                    images_ir.append({
                        "bbox": [bx0, by0, bx1, by1],
                        "bytes": b["image"],
                        "ext": b.get("ext", "png"),
                        "width": b.get("width", 0),
                        "height": b.get("height", 0),
                    })

            # Detect scanned/image-only pages
            is_scanned = (len(text_blocks) == 0 and len(tables) == 0 and len(images_ir) > 0)
            if is_scanned:
                ocr_block = ocr_page_to_blocks(page, language=ocr_language)
                if ocr_block:
                    text_blocks.append(ocr_block)
                    warnings.append(f"Page {p_idx + 1} was scanned and processed via Tesseract OCR.")
                else:
                    warnings.append(f"Page {p_idx + 1} appears image-only/scanned. Install Tesseract OCR or run OCR PDF for editable text.")

            # Order blocks top-to-bottom
            text_blocks.sort(key=lambda item: (item["bbox"][1], item["bbox"][0]))
            columns = detect_columns(text_blocks, pw)

            # Margins inferred from content extents
            all_boxes = [b["bbox"] for b in text_blocks] + [t["bbox"] for t in tables]
            if all_boxes:
                m_left = max(18.0, min(90.0, min(b[0] for b in all_boxes)))
                m_right = max(18.0, min(90.0, pw - max(b[2] for b in all_boxes)))
                m_top = max(18.0, min(90.0, min(b[1] for b in all_boxes)))
                m_bottom = max(18.0, min(90.0, ph - max(b[3] for b in all_boxes)))
            else:
                m_left = m_right = m_top = m_bottom = 36.0

            page_ir: Dict[str, Any] = {
                "page_number": p_idx + 1,
                "width": pw,
                "height": ph,
                "orientation": "landscape" if pw > ph else "portrait",
                "margins": {"left": m_left, "right": m_right, "top": m_top, "bottom": m_bottom},
                "background_color": geom["background_color"],
                "columns": columns,
                "is_scanned": is_scanned,
                "median_font_size": round(median_font, 1),
                "headers": headers,
                "footers": footers,
                "text_blocks": text_blocks,
                "tables": tables,
                "images": images_ir,
                "shapes": shapes,
                "lines": lines,
                "vision_hints": None,
            }

            if use_vision and p_idx < 3:
                page_ir["vision_hints"] = analyze_page_with_vision(page, page_ir)

            page_ir["confidence"] = score_page_analysis(page_ir)
            pages_ir.append(page_ir)
    finally:
        doc.close()

    avg_conf = round(sum(p["confidence"]["overall"] for p in pages_ir) / max(1, len(pages_ir)), 2)
    return {
        "page_count": total_pages,
        "pages": pages_ir,
        "average_confidence": avg_conf,
        "warnings": warnings,
    }

