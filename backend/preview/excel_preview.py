"""Real Excel (.xlsx) multi-worksheet structured preview extractor."""

from pathlib import Path
from typing import Any, Dict, List

import openpyxl


def extract_excel_preview(xlsx_path: Path, max_rows: int = 150, max_cols: int = 30) -> Dict[str, Any]:
    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    sheets_out: List[Dict[str, Any]] = []
    try:
        for ws in wb.worksheets[:20]:
            rows: List[List[Dict[str, Any]]] = []
            for r_idx, row in enumerate(ws.iter_rows(max_row=max_rows, max_col=max_cols), start=1):
                cells: List[Dict[str, Any]] = []
                for cell in row:
                    fill_rgb = None
                    try:
                        if cell.fill and cell.fill.fill_type == "solid" and cell.fill.start_color and cell.fill.start_color.rgb:
                            rgb = str(cell.fill.start_color.rgb)
                            if len(rgb) == 8 and rgb.upper() not in ("00000000", "FFFFFFFF"):
                                fill_rgb = f"#{rgb[2:]}"
                    except Exception:
                        pass
                    bold = bool(cell.font and cell.font.bold)
                    val_str = "" if cell.value is None else str(cell.value)
                    cells.append({"v": val_str, "b": bold, "bg": fill_rgb})
                rows.append(cells)
            sheets_out.append({
                "name": ws.title,
                "total_rows": ws.max_row or len(rows),
                "total_cols": ws.max_column or 0,
                "rows": rows,
            })
    finally:
        wb.close()
    return {"format": "xlsx", "preview_type": "spreadsheet", "sheet_count": len(sheets_out), "sheets": sheets_out}

