"""Deterministic + heuristic confidence scoring for extracted PDF layout elements."""

from typing import Any, Dict, List


def score_page_analysis(page_ir: Dict[str, Any]) -> Dict[str, Any]:
    """Compute transparent diagnostic confidence scores for a single analyzed page."""
    text_blocks = page_ir.get("text_blocks", [])
    tables = page_ir.get("tables", [])
    images = page_ir.get("images", [])
    is_scanned = bool(page_ir.get("is_scanned", False))

    text_conf = 0.96 if text_blocks and not is_scanned else (0.72 if is_scanned and text_blocks else 0.0)
    if tables:
        filled_cells = 0
        total_cells = 0
        for t in tables:
            for row in t.get("rows", []):
                for cell in row:
                    total_cells += 1
                    if cell.get("text", "").strip():
                        filled_cells += 1
        table_conf = round(0.75 + 0.2 * (filled_cells / max(1, total_cells)), 2)
    else:
        table_conf = None

    overall_parts: List[float] = []
    if text_conf > 0:
        overall_parts.append(text_conf)
    if table_conf is not None:
        overall_parts.append(table_conf)
    if images:
        overall_parts.append(0.95)
    overall = round(sum(overall_parts) / max(1, len(overall_parts)), 2) if overall_parts else 0.5

    return {
        "overall": overall,
        "text": round(text_conf, 2),
        "tables": table_conf,
        "images": 0.95 if images else None,
        "is_scanned": is_scanned,
    }

