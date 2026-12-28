"""Deterministic PDF layout detector: vector shapes, lines, fills, background colors, and columns."""

from typing import Any, Dict, List, Tuple

import fitz


def _rgb_to_hex(rgb: Optional[Tuple[float, ...]] = None) -> str:
    if not rgb or len(rgb) < 3:
        return ""
    r = max(0, min(255, int(round(rgb[0] * 255))))
    g = max(0, min(255, int(round(rgb[1] * 255))))
    b = max(0, min(255, int(round(rgb[2] * 255))))
    return f"#{r:02X}{g:02X}{b:02X}"


def detect_shapes_and_background(page: fitz.Page) -> Dict[str, Any]:
    """Extract page background color, filled rectangles, borders, and horizontal/vertical lines from PDF vector drawings."""
    pw, ph = float(page.rect.width), float(page.rect.height)
    bg_hex = "#FFFFFF"
    shapes: List[Dict[str, Any]] = []
    lines: List[Dict[str, Any]] = []

    try:
        drawings = page.get_drawings() or []
    except Exception:
        drawings = []

    for dr in drawings[:400]:
        rect = dr.get("rect")
        if rect is None:
            continue
        x0, y0, x1, y1 = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
        w, h = x1 - x0, y1 - y0
        fill = _rgb_to_hex(dr.get("fill"))
        stroke = _rgb_to_hex(dr.get("color"))
        stroke_w = float(dr.get("width") or 0.75)

        # Full-page background rectangle
        if w >= pw * 0.92 and h >= ph * 0.92 and fill:
            bg_hex = fill
            continue

        # Thin horizontal or vertical line/divider
        if (h <= 2.5 and w >= 12) or (w <= 2.5 and h >= 12):
            lines.append({
                "bbox": [x0, y0, x1, y1],
                "color": stroke or fill or "#94A3B8",
                "width": max(0.5, min(6.0, stroke_w)),
                "orientation": "horizontal" if w >= h else "vertical",
            })
            continue

        # Meaningful filled/stroked rectangular shape
        if w >= 8 and h >= 8 and (fill or stroke):
            # Ignore pure-white borderless full-area masks
            if fill == "#FFFFFF" and not stroke:
                continue
            shapes.append({
                "type": "rect",
                "bbox": [x0, y0, x1, y1],
                "fill": fill,
                "stroke": stroke,
                "stroke_width": max(0.5, min(6.0, stroke_w)),
            })

    return {
        "background_color": bg_hex,
        "shapes": shapes[:150],
        "lines": lines[:200],
    }


def detect_alignment(bbox: List[float], page_width: float, margin_left: float = 48.0, margin_right: float = 48.0) -> str:
    """Estimate paragraph alignment from bounding box geometry relative to page margins."""
    x0, _, x1, _ = bbox
    content_w = max(100.0, page_width - margin_left - margin_right)
    block_w = x1 - x0
    center = (x0 + x1) / 2.0
    page_center = page_width / 2.0

    if block_w >= content_w * 0.85:
        return "left"
    if abs(center - page_center) <= 24.0 and x0 > margin_left + 18:
        return "center"
    if abs((page_width - margin_right) - x1) <= 20.0 and x0 > page_width * 0.4:
        return "right"
    return "left"


def detect_columns(text_blocks: List[Dict[str, Any]], page_width: float) -> int:
    """Detect whether text blocks are organized in 2+ side-by-side columns."""
    if len(text_blocks) < 4:
        return 1
    mid = page_width / 2.0
    left_only = 0
    right_only = 0
    for b in text_blocks:
        x0, _, x1, _ = b["bbox"]
        if x1 < mid + 8 and (x1 - x0) < page_width * 0.48:
            left_only += 1
        elif x0 > mid - 8 and (x1 - x0) < page_width * 0.48:
            right_only += 1
    if left_only >= 2 and right_only >= 2:
        return 2
    return 1

