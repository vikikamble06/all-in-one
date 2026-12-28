"""Advanced IR-driven PDF -> Word (.docx) reconstructor supporting Editable and Visual-Fidelity modes."""

import io
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

from ai.document_analyzer import analyze_pdf_document

ProgressFn = Optional[Callable[[int, str], None]]

ALIGN_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def _hex_to_rgb(hex_color: str) -> RGBColor:
    h = (hex_color or "#111827").lstrip("#")
    if len(h) != 6:
        return RGBColor(17, 24, 39)
    try:
        return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return RGBColor(17, 24, 39)


def _set_cell_shading(cell, fill_hex: str) -> None:
    h = (fill_hex or "").lstrip("#").upper()
    if len(h) != 6 or h == "FFFFFF":
        return
    try:
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{h}"/>')
        cell._tc.get_or_add_tcPr().append(shading)
    except Exception:
        pass


def _set_cell_borders(cell, color_hex: str = "94A3B8", sz: str = "6") -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f"</w:tcBorders>"
    )
    tcPr.append(borders)


def _set_cell_width_pt(cell, width_pt: float) -> None:
    try:
        tcPr = cell._tc.get_or_add_tcPr()
        tcW = OxmlElement("w:tcW")
        tcW.set(qn("w:w"), str(max(200, int(width_pt * 20))))
        tcW.set(qn("w:type"), "dxa")
        tcPr.append(tcW)
    except Exception:
        pass


def _set_row_height_pt(row, height_pt: float) -> None:
    try:
        trPr = row._tr.get_or_add_trPr()
        trH = OxmlElement("w:trHeight")
        trH.set(qn("w:val"), str(max(180, int(height_pt * 20))))
        trH.set(qn("w:hRule"), "atLeast")
        trPr.append(trH)
    except Exception:
        pass


def _add_paragraph_border_bottom(paragraph, color_hex: str = "CBD5E1") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="6" w:space="2" w:color="{color_hex.lstrip("#")}"/>'
        f"</w:pBdr>"
    )
    pPr.append(pBdr)


def convert_pdf_to_word(
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Reconstruct a PDF into a high-fidelity editable or visual-fidelity DOCX document."""
    opts = options or {}
    mode = str(opts.get("mode", "editable")).lower()  # editable | visual_fidelity
    password = opts.get("password")
    orig_stem = Path(opts.get("original_filename") or input_path.name).stem
    out_name = f"{orig_stem}.docx"
    out_path = output_dir / out_name

    # Mode B: Exact visual-fidelity background pages
    if mode == "visual_fidelity":
        if progress:
            progress(25, "Rendering PDF pages for visual-fidelity DOCX...")
        src = fitz.open(str(input_path))
        if src.is_encrypted and (not password or not src.authenticate(password)):
            src.close()
            raise ValueError("PDF is password-protected; please provide the correct password.")
        wdoc = Document()
        try:
            for p_idx in range(src.page_count):
                page = src[p_idx]
                pw_in, ph_in = page.rect.width / 72.0, page.rect.height / 72.0
                sec = wdoc.sections[0] if p_idx == 0 else wdoc.add_section()
                sec.page_width = Inches(pw_in)
                sec.page_height = Inches(ph_in)
                sec.orientation = WD_ORIENT.LANDSCAPE if pw_in > ph_in else WD_ORIENT.PORTRAIT
                sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(0)
                pix = page.get_pixmap(dpi=180, alpha=False)
                buf = io.BytesIO(pix.tobytes("png"))
                wdoc.add_picture(buf, width=Inches(pw_in))
                if progress:
                    progress(25 + int(((p_idx + 1) / max(1, src.page_count)) * 60), f"Embedded page {p_idx + 1}/{src.page_count}...")
            page_count = src.page_count
        finally:
            src.close()
        wdoc.save(str(out_path))
        return {
            "output_path": out_path,
            "output_filename": out_name,
            "output_mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "warnings": [
                "Visual-Fidelity mode embeds high-resolution rendered pages for exact appearance; page content is image-based rather than editable text."
            ],
            "metadata": {
                "engine": "visual_fidelity_docx",
                "conversion_mode": "visual_fidelity",
                "page_count": page_count,
                "original_filename": opts.get("original_filename") or input_path.name,
                "output_size_bytes": out_path.stat().st_size,
            },
        }

    # Mode A: AI Layout-IR Fully Editable Reconstruction
    ir = analyze_pdf_document(input_path, password=password, use_vision=bool(opts.get("use_vision", False)), progress=progress)
    warnings: List[str] = list(ir["warnings"])
    wdoc = Document()

    tables_total = 0
    images_total = 0
    headers_preserved = 0

    for p_idx, page_ir in enumerate(ir["pages"]):
        if progress:
            progress(58 + int(((p_idx + 1) / max(1, ir["page_count"])) * 30), f"Reconstructing Word page {p_idx + 1}/{ir['page_count']}...")

        pw_pt, ph_pt = page_ir["width"], page_ir["height"]
        m = page_ir["margins"]
        sec = wdoc.sections[0] if p_idx == 0 else wdoc.add_section()
        sec.page_width = Inches(pw_pt / 72.0)
        sec.page_height = Inches(ph_pt / 72.0)
        sec.orientation = WD_ORIENT.LANDSCAPE if pw_pt > ph_pt else WD_ORIENT.PORTRAIT
        sec.left_margin = Pt(m["left"])
        sec.right_margin = Pt(m["right"])
        sec.top_margin = Pt(max(24.0, m["top"] * 0.75))
        sec.bottom_margin = Pt(max(24.0, m["bottom"] * 0.75))

        # Preserve detected headers/footers on first section or when distinct
        if page_ir["headers"] and p_idx == 0:
            sec.header.paragraphs[0].text = " ".join(h["text"] for h in page_ir["headers"])
            headers_preserved += 1
        if page_ir["footers"] and p_idx == 0:
            sec.footer.paragraphs[0].text = " ".join(f["text"] for f in page_ir["footers"])

        # Combine text blocks, tables, images, and horizontal divider lines sorted top-to-bottom
        flow: List[tuple] = []
        for blk in page_ir["text_blocks"]:
            flow.append(("text", blk["bbox"][1], blk))
        for tbl in page_ir["tables"]:
            flow.append(("table", tbl["bbox"][1], tbl))
        for img in page_ir["images"]:
            flow.append(("image", img["bbox"][1], img))
        for ln in page_ir["lines"]:
            if ln["orientation"] == "horizontal" and (ln["bbox"][2] - ln["bbox"][0]) >= pw_pt * 0.35:
                flow.append(("hline", ln["bbox"][1], ln))

        flow.sort(key=lambda item: item[1])
        avail_w_in = max(1.0, (pw_pt - m["left"] - m["right"]) / 72.0)

        for kind, _y, payload in flow:
            if kind == "text":
                if payload.get("is_heading"):
                    lvl = 1 if payload.get("heading_level") == 1 else 2
                    p = wdoc.add_heading("", level=lvl)
                else:
                    p = wdoc.add_paragraph()

                p.alignment = ALIGN_MAP.get(payload.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(4 if not payload.get("is_heading") else 6)
                if payload.get("is_bullet"):
                    p.paragraph_format.left_indent = Pt(18)

                for ln_idx, ln in enumerate(payload.get("lines", [])):
                    if ln_idx > 0:
                        p.add_run(" ")
                    for sp in ln.get("spans", []):
                        run = p.add_run(sp["text"])
                        run.font.name = sp.get("font") or "Calibri"
                        run.font.size = Pt(max(6.5, min(60.0, float(sp.get("size", 11.0)))))
                        run.font.color.rgb = _hex_to_rgb(sp.get("color", "#111827"))
                        run.bold = bool(sp.get("bold", False))
                        run.italic = bool(sp.get("italic", False))
                        run.underline = bool(sp.get("underline", False))
                        if sp.get("superscript"):
                            run.font.superscript = True

            elif kind == "table":
                n_rows, n_cols = payload["num_rows"], payload["num_cols"]
                tbl = wdoc.add_table(rows=n_rows, cols=n_cols)
                tbl.autofit = False
                for r_i, row_ir in enumerate(payload["rows"]):
                    _set_row_height_pt(tbl.rows[r_i], payload["row_heights"][r_i])
                    for c_i, cell_ir in enumerate(row_ir):
                        cell = tbl.cell(r_i, c_i)
                        _set_cell_width_pt(cell, payload["col_widths"][c_i])
                        _set_cell_borders(cell)
                        if cell_ir.get("fill"):
                            _set_cell_shading(cell, cell_ir["fill"])
                        elif r_i == 0 and payload.get("has_header"):
                            _set_cell_shading(cell, "E2E8F0")
                        cell.text = ""
                        cp = cell.paragraphs[0]
                        cp.paragraph_format.space_before = Pt(1)
                        cp.paragraph_format.space_after = Pt(1)
                        crun = cp.add_run(cell_ir.get("text", ""))
                        cst = cell_ir.get("style", {})
                        crun.font.name = cst.get("font") or "Calibri"
                        crun.font.size = Pt(max(6.5, min(24.0, float(cst.get("size", 10.0)))))
                        crun.font.color.rgb = _hex_to_rgb(cst.get("color", "#111827"))
                        crun.bold = bool(cst.get("bold", r_i == 0 and payload.get("has_header")))
                        crun.italic = bool(cst.get("italic", False))
                tables_total += 1
                wdoc.add_paragraph("")

            elif kind == "image":
                try:
                    with Image.open(io.BytesIO(payload["bytes"])) as im:
                        buf = io.BytesIO()
                        im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(buf, format="PNG")
                        buf.seek(0)
                    disp_w_in = min(avail_w_in, max(0.4, (payload["bbox"][2] - payload["bbox"][0]) / 72.0))
                    wdoc.add_picture(buf, width=Inches(disp_w_in))
                    images_total += 1
                except Exception:
                    continue

            elif kind == "hline":
                lp = wdoc.add_paragraph()
                lp.paragraph_format.space_before = Pt(0)
                lp.paragraph_format.space_after = Pt(4)
                _add_paragraph_border_bottom(lp, payload.get("color", "#CBD5E1"))

    wdoc.save(str(out_path))
    warnings.append(
        "Reconstructed as an editable DOCX using structured layout analysis (fonts, colors, alignments, tables, borders, images, headers/footers). "
        "Complex multi-column or overlapping graphics may require minor manual adjustment in Word."
    )

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "warnings": warnings,
        "metadata": {
            "engine": "ai_ir_docx_reconstructor",
            "conversion_mode": "editable",
            "page_count": ir["page_count"],
            "tables_detected": tables_total,
            "images_embedded": images_total,
            "headers_preserved": headers_preserved,
            "analysis_confidence": ir["average_confidence"],
            "original_filename": opts.get("original_filename") or input_path.name,
            "output_size_bytes": out_path.stat().st_size,
        },
    }

