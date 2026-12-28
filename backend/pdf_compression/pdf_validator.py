"""PDF integrity, page-count, text-searchability, and byte-size validator."""

import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

import fitz


def find_system_binary(*names: str) -> Optional[str]:
    for n in names:
        found = shutil.which(n)
        if found:
            return found
    return None


def validate_pdf(
    pdf_path: Path,
    expected_pages: Optional[int] = None,
    check_text_layer: bool = False,
) -> Dict[str, Any]:
    """Validate that pdf_path exists, opens cleanly, has expected page count, and passes qpdf --check when installed."""
    result: Dict[str, Any] = {
        "valid": False,
        "size_bytes": 0,
        "page_count": 0,
        "text_chars": 0,
        "text_searchable": False,
        "qpdf_checked": False,
        "qpdf_passed": None,
        "error": None,
    }

    if not pdf_path or not pdf_path.exists():
        result["error"] = "Output PDF file does not exist."
        return result

    size_bytes = pdf_path.stat().st_size
    result["size_bytes"] = size_bytes
    if size_bytes == 0:
        result["error"] = "Output PDF file is empty (0 bytes)."
        return result

    try:
        with fitz.open(str(pdf_path)) as doc:
            pages = doc.page_count
            result["page_count"] = pages
            if pages < 1:
                result["error"] = "Output PDF contains 0 pages."
                return result
            if expected_pages is not None and pages != expected_pages:
                result["error"] = f"Page count mismatch: expected {expected_pages}, got {pages}."
                return result
            # Verify every page loads without error and optionally count searchable chars
            total_chars = 0
            for idx in range(pages):
                page = doc[idx]
                if page.rect.width <= 0 or page.rect.height <= 0:
                    result["error"] = f"Page {idx + 1} has invalid dimensions."
                    return result
                if check_text_layer or idx < 5:
                    total_chars += len(page.get_text("text").strip())
            result["text_chars"] = total_chars
            result["text_searchable"] = total_chars > 0
    except Exception as exc:
        result["error"] = f"PyMuPDF failed to open output PDF: {exc}"
        return result

    # Optional structural validation with qpdf --check
    qpdf = find_system_binary("qpdf")
    if qpdf:
        result["qpdf_checked"] = True
        try:
            proc = subprocess.run(
                [qpdf, "--check", str(pdf_path)],
                capture_output=True,
                text=True,
                timeout=30,
                shell=False,
                check=False,
            )
            # qpdf exit 0 = clean, exit 3 = warnings only (still valid)
            if proc.returncode in (0, 3):
                result["qpdf_passed"] = True
            else:
                result["qpdf_passed"] = False
                result["error"] = f"qpdf --check failed: {(proc.stderr or proc.stdout).strip()[:200]}"
                return result
        except Exception:
            result["qpdf_passed"] = None

    result["valid"] = True
    return result
