"""Text extraction and comparison between source PDF and converted DOCX/XLSX/PPTX."""

import re
from pathlib import Path
from typing import Any, Dict, Set

import fitz


def _words(text: str) -> Set[str]:
    return {w.lower() for w in re.findall(r"\b\w{3,}\b", text or "")}


def extract_text_any(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        with fitz.open(str(path)) as doc:
            return "\n".join(pg.get_text("text") for pg in doc)
    if ext == ".docx":
        from docx import Document
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs]
        for t in doc.tables:
            for r in t.rows:
                for c in r.cells:
                    parts.append(c.text)
        return "\n".join(parts)
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        parts = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                parts.extend(str(v) for v in row if v is not None)
        wb.close()
        return "\n".join(parts)
    if ext == ".pptx":
        from pptx import Presentation
        prs = Presentation(str(path))
        parts = []
        for sl in prs.slides:
            for sh in sl.shapes:
                if sh.has_text_frame:
                    parts.append(sh.text_frame.text)
                elif sh.has_table:
                    for r in sh.table.rows:
                        for c in r.cells:
                            parts.append(c.text)
        return "\n".join(parts)
    return ""


def compare_document_text(source_path: Path, output_path: Path) -> Dict[str, Any]:
    src_txt = extract_text_any(source_path)
    out_txt = extract_text_any(output_path)
    sw, ow = _words(src_txt), _words(out_txt)
    if not sw:
        return {"text_coverage_percent": None, "source_word_count": 0, "output_word_count": len(ow), "missing_sample": []}
    matched = len(sw & ow)
    coverage = round((matched / len(sw)) * 100.0, 1)
    missing = sorted(sw - ow)[:15]
    return {
        "text_coverage_percent": coverage,
        "source_word_count": len(sw),
        "output_word_count": len(ow),
        "missing_sample": missing,
    }

