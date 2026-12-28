"""Read-only preflight inspection for Office-to-PDF conversion.

Detects format, complexity signals, and missing fonts. NEVER rewrites, summarizes, or renders the document.
"""

from pathlib import Path
from typing import Any, Dict, List

from converters.font_manager import check_document_fonts


def run_preflight(input_path: Path) -> Dict[str, Any]:
    ext = input_path.suffix.lower()
    font_report = check_document_fonts(input_path)
    warnings: List[str] = []
    complexity = "standard"
    details: Dict[str, Any] = {}

    if font_report["missing_fonts"]:
        shown = ", ".join(font_report["missing_fonts"][:8])
        extra = f" (+{len(font_report['missing_fonts']) - 8} more)" if len(font_report["missing_fonts"]) > 8 else ""
        warnings.append(
            f"Missing system font(s) detected: {shown}{extra}. "
            "The rendering engine may substitute fonts, which can shift line breaks or spacing."
        )

    try:
        if ext == ".pptx":
            from pptx import Presentation

            prs = Presentation(str(input_path))
            charts = 0
            tables = 0
            images = 0
            for slide in prs.slides:
                for sh in slide.shapes:
                    if sh.has_chart:
                        charts += 1
                    if sh.has_table:
                        tables += 1
                    if sh.shape_type == 13:
                        images += 1
            details = {
                "format": "PowerPoint",
                "slide_count": len(prs.slides),
                "slide_size_pt": f"{prs.slide_width.pt:.1f}x{prs.slide_height.pt:.1f}",
                "charts": charts,
                "tables": tables,
                "images": images,
            }
            if charts > 0 or len(prs.slides) > 30:
                complexity = "high"
        elif ext == ".docx":
            from docx import Document

            doc = Document(str(input_path))
            details = {
                "format": "Word",
                "paragraphs": len(doc.paragraphs),
                "tables": len(doc.tables),
                "sections": len(doc.sections),
            }
            if len(doc.tables) > 5 or len(doc.sections) > 2:
                complexity = "high"
        elif ext == ".xlsx":
            import openpyxl

            wb = openpyxl.load_workbook(str(input_path), read_only=True, data_only=False)
            details = {
                "format": "Excel",
                "worksheet_count": len(wb.sheetnames),
                "worksheets": wb.sheetnames[:30],
            }
            wb.close()
            if details["worksheet_count"] > 3:
                complexity = "high"
        else:
            details = {"format": ext.upper().lstrip(".")}
    except Exception:
        details = {"format": ext.upper().lstrip(".")}

    return {
        "extension": ext,
        "complexity": complexity,
        "details": details,
        "fonts": font_report,
        "warnings": warnings,
    }

