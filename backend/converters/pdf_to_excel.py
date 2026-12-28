"""Advanced IR-driven PDF -> Excel (.xlsx) reconstructor preserving coordinates, styles, widths, heights, colors, and sheet modes."""

import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ai.document_analyzer import analyze_pdf_document

ProgressFn = Optional[Callable[[int, str], None]]


def _clean_hex(color_hex: str) -> Optional[str]:
    h = (color_hex or "").lstrip("#").upper()
    return h if len(h) == 6 and re.fullmatch(r"[0-9A-F]{6}", h) else None


def _parse_numeric_value(raw: str) -> Tuple[Any, Optional[str]]:
    """Detect clean numeric/currency/percentage values so Excel preserves real usable numbers."""
    s = (raw or "").strip()
    if not s:
        return "", None
    if re.fullmatch(r"-?\d{1,3}(,\d{3})*(\.\d+)?", s) or re.fullmatch(r"-?\d+\.\d+", s):
        try:
            return float(s.replace(",", "")), "#,##0.00" if "." in s else "#,##0"
        except ValueError:
            pass
    if re.fullmatch(r"-?\d+", s):
        try:
            return int(s), "0"
        except ValueError:
            pass
    if re.fullmatch(r"\$\s*-?\d{1,3}(,\d{3})*(\.\d+)?", s):
        try:
            return float(s.replace("$", "").replace(",", "").strip()), "$#,##0.00"
        except ValueError:
            pass
    if re.fullmatch(r"-?\d+(\.\d+)?%", s):
        try:
            return float(s[:-1]) / 100.0, "0.0%"
        except ValueError:
            pass
    return s, None


def _write_table_to_sheet(ws, table_ir: Dict[str, Any], start_row: int = 1) -> int:
    thin = Side(border_style="thin", color="94A3B8")
    med = Side(border_style="medium", color="475569")
    border_cell = Border(left=thin, right=thin, top=thin, bottom=thin)
    border_hdr = Border(left=thin, right=thin, top=med, bottom=med)

    for r_i, row_ir in enumerate(table_ir["rows"]):
        xl_row = start_row + r_i
        # Convert PDF pt height to Excel row height (approx 1:1 pt)
        ws.row_dimensions[xl_row].height = max(16.0, min(140.0, float(table_ir["row_heights"][r_i]) * 1.15))

        for c_i, cell_ir in enumerate(row_ir):
            xl_col = c_i + 1
            val, num_fmt = _parse_numeric_value(cell_ir.get("text", ""))
            cell = ws.cell(row=xl_row, column=xl_col, value=val)
            if num_fmt:
                cell.number_format = num_fmt

            cst = cell_ir.get("style", {})
            font_color = _clean_hex(cst.get("color", "")) or "111827"
            is_hdr = (r_i == 0 and table_ir.get("has_header"))
            cell.font = Font(
                name=cst.get("font") or "Calibri",
                size=max(8, min(20, float(cst.get("size", 10.0)))),
                bold=bool(cst.get("bold", is_hdr)),
                italic=bool(cst.get("italic", False)),
                color=font_color,
            )
            fill_hex = _clean_hex(cell_ir.get("fill", ""))
            if fill_hex and fill_hex != "FFFFFF":
                cell.fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
            elif is_hdr:
                cell.fill = PatternFill(start_color="E0E7FF", end_color="E0E7FF", fill_type="solid")

            cell.border = border_hdr if is_hdr else border_cell
            h_align = "right" if isinstance(val, (int, float)) else "left"
            cell.alignment = Alignment(horizontal=h_align, vertical="center", wrap_text=True)

            # Set column width derived from PDF geometry (~pt / 6.2 chars)
            col_letter = get_column_letter(xl_col)
            geom_w = max(8.0, min(60.0, float(table_ir["col_widths"][c_i]) / 5.5))
            content_w = min(55.0, max(8.0, len(str(cell_ir.get("text", ""))) * 1.08 + 2))
            prev_w = ws.column_dimensions[col_letter].width or 0
            ws.column_dimensions[col_letter].width = max(prev_w, geom_w, content_w)

    return start_row + len(table_ir["rows"])


def convert_pdf_to_excel(
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Reconstruct PDF tables and structured text into styled XLSX worksheets."""
    opts = options or {}
    sheet_mode = str(opts.get("sheet_mode", "auto")).lower()  # auto | single | per_page | per_table
    orig_stem = Path(opts.get("original_filename") or input_path.name).stem
    out_name = f"{orig_stem}.xlsx"
    out_path = output_dir / out_name

    ir = analyze_pdf_document(
        input_path,
        password=opts.get("password"),
        use_vision=bool(opts.get("use_vision", False)),
        progress=progress,
    )
    warnings: List[str] = list(ir["warnings"])
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    all_tables = []
    for pg in ir["pages"]:
        for t_idx, t in enumerate(pg["tables"]):
            all_tables.append((pg["page_number"], t_idx + 1, t))

    tables_count = len(all_tables)

    if tables_count > 0:
        if sheet_mode == "single":
            ws = wb.create_sheet(title="All_Tables")
            cursor = 1
            for pnum, tidx, tbl in all_tables:
                hdr = ws.cell(row=cursor, column=1, value=f"Page {pnum} – Table {tidx}")
                hdr.font = Font(bold=True, size=11, color="4F46E5")
                cursor = _write_table_to_sheet(ws, tbl, start_row=cursor + 1) + 1
        elif sheet_mode == "per_page":
            for pg in ir["pages"]:
                ws = wb.create_sheet(title=f"Page_{pg['page_number']}"[:31])
                cursor = 1
                if pg["tables"]:
                    for tbl in pg["tables"]:
                        cursor = _write_table_to_sheet(ws, tbl, start_row=cursor) + 1
                else:
                    ws.cell(row=1, column=1, value="Page Text (no structured table detected)").font = Font(bold=True)
                    for i, b in enumerate(pg["text_blocks"], start=2):
                        ws.cell(row=i, column=1, value=b["text"])
                    ws.column_dimensions["A"].width = 80
        else:
            # per_table or auto -> clean named worksheet per table
            for pnum, tidx, tbl in all_tables:
                ws = wb.create_sheet(title=f"P{pnum}_Table{tidx}"[:31])
                _write_table_to_sheet(ws, tbl, start_row=1)
                ws.freeze_panes = "A2" if tbl.get("has_header") else None

        # Also preserve non-tabular headings/notes inside an extra sheet in auto mode
        if sheet_mode == "auto":
            extra_rows = []
            for pg in ir["pages"]:
                for b in pg["text_blocks"]:
                    if b["text"].strip():
                        extra_rows.append((pg["page_number"], b["text"].strip()))
            if extra_rows:
                ws_notes = wb.create_sheet(title="Document_Text")
                ws_notes.cell(row=1, column=1, value="Page").font = Font(bold=True)
                ws_notes.cell(row=1, column=2, value="Text").font = Font(bold=True)
                for idx, (pn, txt) in enumerate(extra_rows, start=2):
                    ws_notes.cell(row=idx, column=1, value=pn)
                    c = ws_notes.cell(row=idx, column=2, value=txt)
                    c.alignment = Alignment(wrap_text=True, vertical="top")
                ws_notes.column_dimensions["A"].width = 8
                ws_notes.column_dimensions["B"].width = 95
    else:
        warnings.append(
            "No structured tables were automatically detected. Preserved extracted document text lines in worksheets for manual organization."
        )
        ws = wb.create_sheet(title="Extracted_Content")
        ws.cell(row=1, column=1, value="Page").font = Font(bold=True)
        ws.cell(row=1, column=2, value="Section / Text").font = Font(bold=True)
        row_num = 2
        for pg in ir["pages"]:
            for b in pg["text_blocks"]:
                c1 = ws.cell(row=row_num, column=1, value=pg["page_number"])
                c2 = ws.cell(row=row_num, column=2, value=b["text"])
                c2.alignment = Alignment(wrap_text=True, vertical="top")
                if b.get("is_heading"):
                    c2.font = Font(bold=True, size=12, color="1E293B")
                row_num += 1
        ws.column_dimensions["A"].width = 8
        ws.column_dimensions["B"].width = 95

    wb.save(str(out_path))
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "warnings": warnings,
        "metadata": {
            "engine": "ai_ir_excel_reconstructor",
            "sheet_mode": sheet_mode,
            "tables_detected": tables_count,
            "worksheets": len(wb.sheetnames),
            "worksheet_names": wb.sheetnames,
            "page_count": ir["page_count"],
            "analysis_confidence": ir["average_confidence"],
            "original_filename": opts.get("original_filename") or input_path.name,
            "output_size_bytes": out_path.stat().st_size,
        },
    }

