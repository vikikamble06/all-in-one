"""Advanced IR-driven PDF -> PowerPoint (.pptx) reconstructor supporting Visual-Fidelity and Editable modes."""

import io
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from ai.document_analyzer import analyze_pdf_document

ProgressFn = Optional[Callable[[int, str], None]]

PPT_ALIGN = {
    "left": PP_ALIGN.LEFT,
    "center": PP_ALIGN.CENTER,
    "right": PP_ALIGN.RIGHT,
    "justify": PP_ALIGN.JUSTIFY,
}


def _hex_rgb(h: str) -> RGBColor:
    c = (h or "#111827").lstrip("#")
    if len(c) != 6:
        return RGBColor(17, 24, 39)
    try:
        return RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return RGBColor(17, 24, 39)


def convert_pdf_to_powerpoint(
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Convert PDF pages to PowerPoint slides preserving exact aspect ratio, backgrounds, shapes, tables, text, and images."""
    opts = options or {}
    mode = str(opts.get("mode", "editable")).lower()  # visual_fidelity | image | editable
    if mode == "image":
        mode = "visual_fidelity"
    password = opts.get("password")
    orig_stem = Path(opts.get("original_filename") or input_path.name).stem
    out_name = f"{orig_stem}.pptx"
    out_path = output_dir / out_name

    # Mode A: Visual Fidelity (exact pixel match, no cropping or distortion)
    if mode == "visual_fidelity":
        src = fitz.open(str(input_path))
        if src.is_encrypted and (not password or not src.authenticate(password)):
            src.close()
            raise ValueError("PDF is password-protected; please provide the correct password.")
        first = src[0].rect
        prs = Presentation()
        prs.slide_width = Inches(first.width / 72.0)
        prs.slide_height = Inches(first.height / 72.0)
        blank = prs.slide_layouts[6]
        total = src.page_count
        try:
            for p_idx in range(total):
                page = src[p_idx]
                slide = prs.slides.add_slide(blank)
                pix = page.get_pixmap(dpi=180, alpha=False)
                buf = io.BytesIO(pix.tobytes("png"))
                # Fit preserving exact aspect ratio without distortion
                pw_in, ph_in = page.rect.width / 72.0, page.rect.height / 72.0
                scale = min(prs.slide_width.inches / pw_in, prs.slide_height.inches / ph_in)
                dw, dh = pw_in * scale, ph_in * scale
                left = (prs.slide_width.inches - dw) / 2.0
                top = (prs.slide_height.inches - dh) / 2.0
                slide.shapes.add_picture(buf, Inches(left), Inches(top), width=Inches(dw), height=Inches(dh))
                if progress:
                    progress(20 + int(((p_idx + 1) / max(1, total)) * 68), f"Rendered slide {p_idx + 1}/{total}...")
        finally:
            src.close()
        prs.save(str(out_path))
        return {
            "output_path": out_path,
            "output_filename": out_name,
            "output_mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "warnings": ["Visual-Fidelity mode places full-resolution slide renders for exact appearance; slide text is image-based."],
            "metadata": {
                "engine": "visual_fidelity_pptx",
                "conversion_mode": "visual_fidelity",
                "slide_count": total,
                "page_count": total,
                "original_filename": opts.get("original_filename") or input_path.name,
                "output_size_bytes": out_path.stat().st_size,
            },
        }

    # Mode B: Fully Editable AI Layout-IR Reconstruction
    ir = analyze_pdf_document(input_path, password=password, use_vision=bool(opts.get("use_vision", False)), progress=progress)
    warnings: List[str] = list(ir["warnings"])
    first_pg = ir["pages"][0]
    prs = Presentation()
    prs.slide_width = Inches(first_pg["width"] / 72.0)
    prs.slide_height = Inches(first_pg["height"] / 72.0)
    blank = prs.slide_layouts[6]

    tables_total = 0
    shapes_total = 0

    for p_idx, page_ir in enumerate(ir["pages"]):
        slide = prs.slides.add_slide(blank)
        if progress:
            progress(58 + int(((p_idx + 1) / max(1, ir["page_count"])) * 30), f"Reconstructing slide {p_idx + 1}/{ir['page_count']}...")

        # 1. Slide background color
        bg_hex = page_ir.get("background_color", "#FFFFFF")
        if bg_hex:
            bg = slide.background.fill
            bg.solid()
            bg.fore_color.rgb = _hex_rgb(bg_hex)

        # 2. Vector shapes (behind text)
        for sh_ir in page_ir.get("shapes", [])[:60]:
            x0, y0, x1, y1 = sh_ir["bbox"]
            w, h = x1 - x0, y1 - y0
            if w < 10 or h < 10:
                continue
            try:
                shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x0 / 72.0), Inches(y0 / 72.0), Inches(w / 72.0), Inches(h / 72.0))
                if sh_ir.get("fill"):
                    shp.fill.solid()
                    shp.fill.fore_color.rgb = _hex_rgb(sh_ir["fill"])
                else:
                    shp.fill.background()
                if sh_ir.get("stroke"):
                    shp.line.color.rgb = _hex_rgb(sh_ir["stroke"])
                    shp.line.width = Pt(sh_ir.get("stroke_width", 0.75))
                else:
                    shp.line.fill.background()
                shapes_total += 1
            except Exception:
                continue

        # 3. Images
        for img_ir in page_ir.get("images", []):
            x0, y0, x1, y1 = img_ir["bbox"]
            w_in, h_in = max(0.2, (x1 - x0) / 72.0), max(0.2, (y1 - y0) / 72.0)
            try:
                with Image.open(io.BytesIO(img_ir["bytes"])) as im:
                    buf = io.BytesIO()
                    im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(buf, format="PNG")
                    buf.seek(0)
                slide.shapes.add_picture(buf, Inches(x0 / 72.0), Inches(y0 / 72.0), width=Inches(w_in), height=Inches(h_in))
            except Exception:
                continue

        # 4. Editable native PowerPoint tables
        for tbl_ir in page_ir.get("tables", []):
            tx0, ty0, tx1, ty1 = tbl_ir["bbox"]
            n_r, n_c = tbl_ir["num_rows"], tbl_ir["num_cols"]
            if n_r < 1 or n_c < 1:
                continue
            try:
                ppt_tbl = slide.shapes.add_table(
                    n_r, n_c,
                    Inches(tx0 / 72.0), Inches(ty0 / 72.0),
                    Inches(max(0.5, (tx1 - tx0) / 72.0)), Inches(max(0.3, (ty1 - ty0) / 72.0)),
                ).table
                for r_i, row in enumerate(tbl_ir["rows"]):
                    for c_i, cell_ir in enumerate(row):
                        c = ppt_tbl.cell(r_i, c_i)
                        c.text = cell_ir.get("text", "")
                        if cell_ir.get("fill") and cell_ir["fill"].upper() != "#FFFFFF":
                            c.fill.solid()
                            c.fill.fore_color.rgb = _hex_rgb(cell_ir["fill"])
                        cst = cell_ir.get("style", {})
                        for p in c.text_frame.paragraphs:
                            for run in p.runs:
                                run.font.name = cst.get("font") or "Calibri"
                                run.font.size = Pt(max(7, min(28, float(cst.get("size", 10)))))
                                run.font.bold = bool(cst.get("bold", r_i == 0 and tbl_ir.get("has_header")))
                                run.font.color.rgb = _hex_rgb(cst.get("color", "#111827"))
                tables_total += 1
            except Exception:
                continue

        # 5. Text boxes preserving coordinates, fonts, colors, bold/italic, alignment
        for blk in page_ir.get("text_blocks", []) + page_ir.get("headers", []) + page_ir.get("footers", []):
            bx0, by0, bx1, by1 = blk["bbox"]
            tb = slide.shapes.add_textbox(
                Inches(max(0, bx0 / 72.0)),
                Inches(max(0, by0 / 72.0)),
                Inches(max(0.4, (bx1 - bx0) / 72.0 + 0.12)),
                Inches(max(0.25, (by1 - by0) / 72.0 + 0.08)),
            )
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(1)
            for l_idx, ln in enumerate(blk.get("lines", [])):
                p = tf.paragraphs[0] if l_idx == 0 else tf.add_paragraph()
                p.alignment = PPT_ALIGN.get(blk.get("alignment", "left"), PP_ALIGN.LEFT)
                for sp in ln.get("spans", []):
                    r = p.add_run()
                    r.text = sp["text"]
                    r.font.name = sp.get("font") or "Calibri"
                    r.font.size = Pt(max(6, min(72, float(sp.get("size", 12)))))
                    r.font.bold = bool(sp.get("bold", False))
                    r.font.italic = bool(sp.get("italic", False))
                    r.font.color.rgb = _hex_rgb(sp.get("color", "#111827"))

    prs.save(str(out_path))
    warnings.append(
        "Editable reconstruction preserves coordinates, backgrounds, shapes, tables, images, and text formatting. "
        "Switch to Visual-Fidelity mode for pixel-identical complex charts or decorative graphics."
    )
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "warnings": warnings,
        "metadata": {
            "engine": "ai_ir_pptx_reconstructor",
            "conversion_mode": "editable",
            "slide_count": ir["page_count"],
            "page_count": ir["page_count"],
            "tables_detected": tables_total,
            "shapes_reconstructed": shapes_total,
            "analysis_confidence": ir["average_confidence"],
            "original_filename": opts.get("original_filename") or input_path.name,
            "output_size_bytes": out_path.stat().st_size,
        },
    }

