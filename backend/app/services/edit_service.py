"""Edit PDF service: rotate, page numbers, watermark, crop, edit annotations/content, PDF forms."""

import base64
import io
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
from PIL import Image

from app.services.utils import (
    ProcessingError,
    hex_to_rgb_norm,
    open_pdf_checked,
    parse_page_ranges,
    verify_pdf_output,
)

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def rotate_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    angle = int(options.get("angle", 90))
    if angle not in (90, 180, 270, -90, -180, -270):
        raise ProcessingError("Rotation angle must be a multiple of 90 (e.g., 90, 180, 270).")
    pages_str = str(options.get("pages", "")).strip()

    doc = open_pdf_checked(input_path, password=options.get("password"))
    target_indices = parse_page_ranges(pages_str, doc.page_count) if pages_str else list(range(doc.page_count))
    _emit(progress, 45, f"Rotating {len(target_indices)} page(s) by {angle}°...")

    for idx in target_indices:
        page = doc[idx]
        page.set_rotation((page.rotation + angle) % 360)

    out_name = "rotated.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()

    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {"rotated_pages": len(target_indices), "angle": angle, "total_pages": pages, "output_size_bytes": size_bytes},
    }


def add_page_numbers(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    position = str(options.get("position", "bottom-center")).lower()
    font_name = str(options.get("font", "helv")).lower()
    font_map = {"helvetica": "helv", "helv": "helv", "times": "tiro", "tiro": "tiro", "courier": "cour", "cour": "cour"}
    fitz_font = font_map.get(font_name, "helv")
    font_size = max(6.0, min(36.0, float(options.get("font_size", 11))))
    color = hex_to_rgb_norm(str(options.get("color", "#334155")))
    start_number = int(options.get("start_number", 1))
    format_tpl = str(options.get("format", "{n}")).strip() or "{n}"
    margin = max(10.0, min(72.0, float(options.get("margin", 24))))

    doc = open_pdf_checked(input_path, password=options.get("password"))
    total_pages = doc.page_count
    pages_str = str(options.get("pages", "")).strip()
    target_indices = parse_page_ranges(pages_str, total_pages) if pages_str else list(range(total_pages))

    _emit(progress, 35, "Adding page numbers...")
    for order_idx, p_idx in enumerate(target_indices):
        page = doc[p_idx]
        rect = page.rect
        num = start_number + order_idx
        label = (
            format_tpl.replace("{n}", str(num))
            .replace("{total}", str(start_number + len(target_indices) - 1))
            .replace("{page}", str(p_idx + 1))
        )
        tw = fitz.get_text_length(label, fontname=fitz_font, fontsize=font_size)

        if "top" in position:
            y = margin + font_size
        else:
            y = rect.height - margin

        if "left" in position:
            x = margin
        elif "right" in position:
            x = rect.width - margin - tw
        else:
            x = (rect.width - tw) / 2.0

        page.insert_text(fitz.Point(x, y), label, fontname=fitz_font, fontsize=font_size, color=color)

    out_name = "numbered.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {"numbered_pages": len(target_indices), "position": position, "total_pages": pages, "output_size_bytes": size_bytes},
    }


def add_watermark(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    watermark_image_path: Optional[Path] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    wm_type = str(options.get("watermark_type", "text")).lower()  # text | image
    text = str(options.get("text", "CONFIDENTIAL")).strip()
    opacity = max(0.05, min(1.0, float(options.get("opacity", 0.3))))
    rotation = float(options.get("rotation", 45))
    font_size = max(12.0, min(120.0, float(options.get("font_size", 48))))
    color = hex_to_rgb_norm(str(options.get("color", "#64748b")))
    position = str(options.get("position", "center")).lower()
    pages_str = str(options.get("pages", "")).strip()

    doc = open_pdf_checked(input_path, password=options.get("password"))
    target_indices = parse_page_ranges(pages_str, doc.page_count) if pages_str else list(range(doc.page_count))
    _emit(progress, 35, f"Applying {wm_type} watermark to {len(target_indices)} page(s)...")

    if wm_type == "image":
        if not watermark_image_path or not watermark_image_path.exists():
            doc.close()
            raise ProcessingError("Please upload a watermark image file.")
        with Image.open(watermark_image_path) as im:
            im = im.convert("RGBA")
            alpha = im.split()[3].point(lambda a: int(a * opacity))
            im.putalpha(alpha)
            iw, ih = im.size
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            wm_bytes = buf.getvalue()

        scale_frac = max(0.1, min(0.9, float(options.get("scale", 0.4))))
        for p_idx in target_indices:
            page = doc[p_idx]
            rect = page.rect
            draw_w = rect.width * scale_frac
            draw_h = draw_w * (ih / max(1, iw))
            x0, y0 = _compute_pos(rect.width, rect.height, draw_w, draw_h, position)
            page.insert_image(fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h), stream=wm_bytes, rotate=int(rotation) % 360 if int(rotation) % 90 == 0 else 0, overlay=True)
    else:
        if not text:
            doc.close()
            raise ProcessingError("Please enter watermark text.")
        for p_idx in target_indices:
            page = doc[p_idx]
            rect = page.rect
            tw = fitz.get_text_length(text, fontname="helv", fontsize=font_size)
            cx, cy = rect.width / 2.0, rect.height / 2.0
            if position == "top-left":
                cx, cy = rect.width * 0.25, rect.height * 0.2
            elif position == "top-right":
                cx, cy = rect.width * 0.75, rect.height * 0.2
            elif position == "bottom-left":
                cx, cy = rect.width * 0.25, rect.height * 0.8
            elif position == "bottom-right":
                cx, cy = rect.width * 0.75, rect.height * 0.8

            pivot = fitz.Point(cx, cy)
            # Use Shape with morph rotation matrix and fill_opacity
            origin = fitz.Point(cx - tw / 2.0, cy + font_size * 0.35)
            shape = page.new_shape()
            shape.insert_text(
                origin,
                text,
                fontname="helv",
                fontsize=font_size,
                color=color,
                fill_opacity=opacity,
                morph=(pivot, fitz.Matrix(-rotation)),
            )
            shape.commit(overlay=True)

    out_name = "watermarked.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {"watermark_type": wm_type, "watermarked_pages": len(target_indices), "total_pages": pages, "output_size_bytes": size_bytes},
    }


def _compute_pos(pw: float, ph: float, dw: float, dh: float, pos: str):
    if pos == "top-left":
        return 30.0, 30.0
    if pos == "top-right":
        return pw - dw - 30.0, 30.0
    if pos == "bottom-left":
        return 30.0, ph - dh - 30.0
    if pos == "bottom-right":
        return pw - dw - 30.0, ph - dh - 30.0
    return (pw - dw) / 2.0, (ph - dh) / 2.0


def crop_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Crop pages by margins (in pt or percent) across selected or all pages."""
    top = max(0.0, float(options.get("top", 0)))
    bottom = max(0.0, float(options.get("bottom", 0)))
    left = max(0.0, float(options.get("left", 0)))
    right = max(0.0, float(options.get("right", 0)))
    unit = str(options.get("unit", "pt")).lower()  # pt | percent | mm
    pages_str = str(options.get("pages", "")).strip()

    doc = open_pdf_checked(input_path, password=options.get("password"))
    target_indices = parse_page_ranges(pages_str, doc.page_count) if pages_str else list(range(doc.page_count))
    _emit(progress, 40, f"Cropping {len(target_indices)} page(s)...")

    for p_idx in target_indices:
        page = doc[p_idx]
        r = page.rect
        if unit == "percent":
            lt, rt = r.width * (left / 100.0), r.width * (right / 100.0)
            tp, bt = r.height * (top / 100.0), r.height * (bottom / 100.0)
        elif unit == "mm":
            scale = 72.0 / 25.4
            lt, rt, tp, bt = left * scale, right * scale, top * scale, bottom * scale
        else:
            lt, rt, tp, bt = left, right, top, bottom

        new_rect = fitz.Rect(r.x0 + lt, r.y0 + tp, r.x1 - rt, r.y1 - bt)
        if new_rect.width < 20 or new_rect.height < 20:
            doc.close()
            raise ProcessingError("Crop margins are too large; resulting page would be smaller than 20 pt.")
        page.set_cropbox(new_rect)

    out_name = "cropped.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {"cropped_pages": len(target_indices), "unit": unit, "total_pages": pages, "output_size_bytes": size_bytes},
    }


def edit_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Apply structured edit operations: add text, highlights, shapes, annotations, images, page rotations/deletions, and exact text replacement."""
    operations: List[Dict[str, Any]] = options.get("operations", [])
    if not isinstance(operations, list):
        raise ProcessingError("Invalid edit operations list.")

    doc = open_pdf_checked(input_path, password=options.get("password"))
    warnings: List[str] = []
    applied = 0
    delete_pages: List[int] = []

    _emit(progress, 30, f"Applying {len(operations)} editing operation(s)...")
    for op in operations:
        op_type = str(op.get("type", "")).lower()
        p_num = int(op.get("page", 1))
        if p_num < 1 or p_num > doc.page_count:
            continue
        page = doc[p_num - 1]
        color = hex_to_rgb_norm(str(op.get("color", "#1e293b")))

        if op_type == "text":
            x, y = float(op.get("x", 72)), float(op.get("y", 72))
            text = str(op.get("text", "")).strip()
            size = max(6.0, min(72.0, float(op.get("font_size", 14))))
            if text:
                page.insert_text(fitz.Point(x, y), text, fontsize=size, color=color, fontname="helv")
                applied += 1
        elif op_type == "note":
            x, y = float(op.get("x", 72)), float(op.get("y", 72))
            text = str(op.get("text", "")).strip()
            if text:
                annot = page.add_text_annot(fitz.Point(x, y), text)
                annot.update()
                applied += 1
        elif op_type == "highlight":
            rect = fitz.Rect(
                float(op.get("x", 50)),
                float(op.get("y", 50)),
                float(op.get("x", 50)) + float(op.get("width", 150)),
                float(op.get("y", 50)) + float(op.get("height", 20)),
            )
            annot = page.add_highlight_annot(rect)
            annot.set_colors(stroke=hex_to_rgb_norm(str(op.get("color", "#facc15"))))
            annot.update()
            applied += 1
        elif op_type in ("rect", "rectangle", "circle", "line"):
            x, y = float(op.get("x", 50)), float(op.get("y", 50))
            w, h = float(op.get("width", 120)), float(op.get("height", 60))
            stroke_w = max(0.5, min(12.0, float(op.get("stroke_width", 2))))
            fill_hex = op.get("fill_color")
            fill_rgb = hex_to_rgb_norm(str(fill_hex)) if fill_hex else None
            shape = page.new_shape()
            if op_type in ("rect", "rectangle"):
                shape.draw_rect(fitz.Rect(x, y, x + w, y + h))
            elif op_type == "circle":
                shape.draw_oval(fitz.Rect(x, y, x + w, y + h))
            else:
                shape.draw_line(fitz.Point(x, y), fitz.Point(x + w, y + h))
            shape.finish(color=color, fill=fill_rgb, width=stroke_w)
            shape.commit()
            applied += 1
        elif op_type == "image" and op.get("data_url"):
            try:
                raw_b64 = str(op["data_url"]).split(",", 1)[-1]
                img_bytes = base64.b64decode(raw_b64)
                x, y = float(op.get("x", 60)), float(op.get("y", 60))
                w, h = float(op.get("width", 160)), float(op.get("height", 100))
                page.insert_image(fitz.Rect(x, y, x + w, y + h), stream=img_bytes)
                applied += 1
            except Exception:
                warnings.append(f"Skipped invalid image overlay on page {p_num}.")
        elif op_type == "replace_text":
            find_text = str(op.get("find", "")).strip()
            replace_with = str(op.get("replace", ""))
            if find_text:
                hits = page.search_for(find_text)
                if hits:
                    for rect in hits:
                        page.add_redact_annot(rect, text=replace_with, fontsize=max(8, rect.height * 0.78), fill=(1, 1, 1))
                    page.apply_redactions()
                    applied += len(hits)
                else:
                    warnings.append(f"Text '{find_text}' was not found on page {p_num}.")
        elif op_type == "rotate":
            angle = int(op.get("angle", 90))
            page.set_rotation((page.rotation + angle) % 360)
            applied += 1
        elif op_type == "delete_page":
            delete_pages.append(p_num - 1)

    for idx in sorted(set(delete_pages), reverse=True):
        if doc.page_count > 1:
            doc.delete_page(idx)
            applied += 1
        else:
            warnings.append("Cannot delete the last remaining page of the document.")

    if applied == 0 and not warnings:
        warnings.append("No editing operations were applied; returning the original document.")

    out_name = "edited.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {"operations_applied": applied, "total_pages": pages, "output_size_bytes": size_bytes},
    }


def inspect_or_fill_forms(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Detect existing PDF form fields, fill values, and/or add new text/checkbox/dropdown fields."""
    fill_values: Dict[str, Any] = options.get("fill_values", {}) or {}
    new_fields: List[Dict[str, Any]] = options.get("new_fields", []) or []

    doc = open_pdf_checked(input_path, password=options.get("password"))
    detected_fields: List[Dict[str, Any]] = []
    filled_count = 0
    added_count = 0

    _emit(progress, 35, "Inspecting and updating PDF form fields...")
    for p_idx, page in enumerate(doc):
        for widget in (page.widgets() or []):
            fname = widget.field_name or ""
            ftype = widget.field_type_string or "Unknown"
            detected_fields.append({
                "name": fname,
                "type": ftype,
                "page": p_idx + 1,
                "value": widget.field_value,
            })
            if fname in fill_values:
                val = fill_values[fname]
                if ftype.lower() == "checkbox":
                    widget.field_value = bool(val)
                else:
                    widget.field_value = str(val)
                widget.update()
                filled_count += 1

    # Add new form fields if requested
    for field in new_fields:
        p_num = int(field.get("page", 1))
        if p_num < 1 or p_num > doc.page_count:
            continue
        page = doc[p_num - 1]
        ftype = str(field.get("type", "text")).lower()
        name = str(field.get("name", f"field_{added_count + 1}")).strip()
        x, y = float(field.get("x", 72)), float(field.get("y", 72))
        w, h = float(field.get("width", 180)), float(field.get("height", 24))
        widget = fitz.Widget()
        widget.field_name = name
        widget.rect = fitz.Rect(x, y, x + w, y + h)
        if ftype == "checkbox":
            widget.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
            widget.rect = fitz.Rect(x, y, x + 18, y + 18)
            widget.field_value = bool(field.get("default", False))
        elif ftype == "dropdown":
            widget.field_type = fitz.PDF_WIDGET_TYPE_COMBOBOX
            choices = field.get("choices", ["Option 1", "Option 2"])
            widget.choice_values = [str(c) for c in choices]
            widget.field_value = str(choices[0]) if choices else ""
        else:
            widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
            widget.field_value = str(field.get("default", ""))
            widget.text_fontsize = 11
        widget.border_color = (0.3, 0.35, 0.5)
        widget.fill_color = (0.97, 0.98, 1.0)
        page.add_widget(widget)
        added_count += 1

    out_name = "form_completed.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {
            "detected_fields": detected_fields,
            "filled_count": filled_count,
            "added_count": added_count,
            "total_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }

