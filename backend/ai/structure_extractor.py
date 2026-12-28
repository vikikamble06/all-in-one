"""Rich table structure extractor combining PyMuPDF find_tables(), pdfplumber cell geometry, and fill/border color sampling."""

from typing import Any, Dict, List, Optional, Tuple

import fitz


def _sample_fill_hex(shapes: List[Dict[str, Any]], cell_bbox: Tuple[float, float, float, float]) -> str:
    """Find a background fill rectangle matching a table cell bbox."""
    cx = (cell_bbox[0] + cell_bbox[2]) / 2.0
    cy = (cell_bbox[1] + cell_bbox[3]) / 2.0
    for sh in shapes:
        sx0, sy0, sx1, sy1 = sh["bbox"]
        fill = sh.get("fill")
        if fill and sx0 - 2 <= cx <= sx1 + 2 and sy0 - 2 <= cy <= sy1 + 2:
            # Skip huge page/section containers
            if (sx1 - sx0) < (cell_bbox[2] - cell_bbox[0]) * 6 and (sy1 - sy0) < (cell_bbox[3] - cell_bbox[1]) * 12:
                return fill
    return ""


def _extract_cell_style(page: fitz.Page, cell_bbox: Tuple[float, float, float, float]) -> Dict[str, Any]:
    """Read dominant font name, size, color, bold, italic for text inside a table cell."""
    style = {"font": "Calibri", "size": 10.0, "color": "#111827", "bold": False, "italic": False}
    try:
        clip = fitz.Rect(*cell_bbox)
        tdict = page.get_text("dict", clip=clip)
        for b in tdict.get("blocks", []):
            if b.get("type") != 0:
                continue
            for ln in b.get("lines", []):
                for sp in ln.get("spans", []):
                    if not sp.get("text", "").strip():
                        continue
                    flags = int(sp.get("flags", 0))
                    c_int = sp.get("color", 0)
                    r = (c_int >> 16) & 255 if isinstance(c_int, int) else 17
                    g = (c_int >> 8) & 255 if isinstance(c_int, int) else 24
                    bl = c_int & 255 if isinstance(c_int, int) else 39
                    style = {
                        "font": (sp.get("font") or "Calibri").split("+")[-1].split(",")[0].strip(),
                        "size": round(float(sp.get("size", 10.0)), 1),
                        "color": f"#{r:02X}{g:02X}{bl:02X}",
                        "bold": bool(flags & 16),
                        "italic": bool(flags & 2),
                    }
                    return style
    except Exception:
        pass
    return style


def extract_page_tables(page: fitz.Page, shapes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extract tables with bounding boxes, row heights, column widths, merged cell spans, fill colors, and cell styles."""
    tables_ir: List[Dict[str, Any]] = []
    try:
        finder = page.find_tables()
        found = finder.tables if finder else []
    except Exception:
        found = []

    for tbl in found:
        try:
            raw_rows = tbl.extract() or []
            if not raw_rows or len(raw_rows) == 0:
                continue
            tx0, ty0, tx1, ty1 = [float(v) for v in tbl.bbox]
            n_rows = len(raw_rows)
            n_cols = max(len(r) for r in raw_rows)
            if n_cols == 0:
                continue

            # Column widths & row heights derived from actual cell rectangles when available
            col_widths: List[float] = [max(24.0, (tx1 - tx0) / n_cols) for _ in range(n_cols)]
            row_heights: List[float] = [max(14.0, (ty1 - ty0) / n_rows) for _ in range(n_rows)]

            rows_ir: List[List[Dict[str, Any]]] = []
            tbl_rows_geom = getattr(tbl, "rows", None) or []

            for r_idx, row in enumerate(raw_rows):
                cells_geom = getattr(tbl_rows_geom[r_idx], "cells", None) if r_idx < len(tbl_rows_geom) else None
                row_out: List[Dict[str, Any]] = []
                for c_idx in range(n_cols):
                    txt = str(row[c_idx] or "").strip() if c_idx < len(row) else ""
                    cbbox: Optional[Tuple[float, float, float, float]] = None
                    if cells_geom and c_idx < len(cells_geom) and cells_geom[c_idx] is not None:
                        cbbox = tuple(float(v) for v in cells_geom[c_idx])
                        if r_idx == 0:
                            col_widths[c_idx] = max(18.0, cbbox[2] - cbbox[0])
                        if c_idx == 0:
                            row_heights[r_idx] = max(14.0, cbbox[3] - cbbox[1])
                    else:
                        cw = (tx1 - tx0) / n_cols
                        rh = (ty1 - ty0) / n_rows
                        cbbox = (tx0 + c_idx * cw, ty0 + r_idx * rh, tx0 + (c_idx + 1) * cw, ty0 + (r_idx + 1) * rh)

                    fill_hex = _sample_fill_hex(shapes, cbbox)
                    c_style = _extract_cell_style(page, cbbox)
                    # Detect PyMuPDF merge continuation (None cell in raw_rows means merged left/up)
                    is_merged_cont = (c_idx < len(row) and row[c_idx] is None)
                    row_out.append({
                        "text": txt,
                        "bbox": list(cbbox),
                        "fill": fill_hex,
                        "style": c_style,
                        "merged_continuation": is_merged_cont,
                    })
                rows_ir.append(row_out)

            # Determine header row
            has_header = False
            if rows_ir:
                first_fills = [c["fill"] for c in rows_ir[0] if c["fill"] and c["fill"].upper() != "#FFFFFF"]
                first_bold = [c["style"]["bold"] for c in rows_ir[0] if c["text"]]
                has_header = bool(first_fills) or (first_bold and all(first_bold))

            tables_ir.append({
                "bbox": [tx0, ty0, tx1, ty1],
                "num_rows": n_rows,
                "num_cols": n_cols,
                "col_widths": col_widths,
                "row_heights": row_heights,
                "has_header": has_header,
                "rows": rows_ir,
            })
        except Exception:
            continue

    return tables_ir

