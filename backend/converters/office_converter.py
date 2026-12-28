"""Unified high-fidelity Office-to-PDF orchestrator.

NEVER uses python-docx, python-pptx, or openpyxl to reconstruct document visuals.
Uses native rendering engines ONLY:
  1. LibreOffice Headless (isolated UserInstallation profile) — primary on Linux/Docker or when installed
  2. Licensed Microsoft Office native PDF export (Word/PowerPoint/Excel) — on Windows when installed
  3. Explicit error (HTTP 501) if no native rendering engine is available (never silently alters layout!)
"""

import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from converters.ai_preflight import run_preflight
from converters.conversion_validator import validate_converted_pdf
from converters.libreoffice_engine import convert_with_libreoffice, find_libreoffice_binary
from converters.ms_office_engine import convert_with_ms_office, detect_ms_office_apps

ProgressFn = Optional[Callable[[int, str], None]]


def _infer_kind(ext: str) -> str:
    ext = ext.lower()
    if ext in (".ppt", ".pptx"):
        return "powerpoint"
    if ext in (".doc", ".docx"):
        return "word"
    if ext in (".xls", ".xlsx"):
        return "excel"
    raise ValueError(f"Unsupported Office document format: '{ext}'")


def detect_office_engines() -> Dict[str, Any]:
    ms = detect_ms_office_apps()
    lo = find_libreoffice_binary() is not None
    return {
        "libreoffice": lo,
        "microsoft_word": ms["word"],
        "microsoft_powerpoint": ms["powerpoint"],
        "microsoft_excel": ms["excel"],
        "any_native_engine": lo or any(ms.values()),
    }


def convert_office_to_pdf(
    input_path: Path,
    output_dir: Path,
    kind: Optional[str] = None,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    start = time.perf_counter()
    opts = options or {}
    doc_kind = kind or _infer_kind(input_path.suffix)
    output_dir.mkdir(parents=True, exist_ok=True)
    final_pdf = output_dir / f"{input_path.stem}.pdf"

    # Step 1: Read-only preflight (format, complexity, missing fonts — NEVER modifies source!)
    if progress:
        progress(15, "Running preflight format & font verification...")
    preflight = run_preflight(input_path)
    warnings: List[str] = list(preflight["warnings"])

    # Step 2: Select native rendering engines in priority order
    preferred = str(opts.get("engine", "auto")).lower()
    ms_apps = detect_ms_office_apps()
    has_lo = find_libreoffice_binary() is not None
    has_ms = ms_apps.get(doc_kind, False)

    attempt_order: List[str] = []
    if preferred == "libreoffice":
        if has_lo:
            attempt_order.append("libreoffice")
        if has_ms:
            attempt_order.append("ms_office")
    elif preferred in ("ms_office", "microsoft_office"):
        if has_ms:
            attempt_order.append("ms_office")
        if has_lo:
            attempt_order.append("libreoffice")
    else:
        # On Windows where native Microsoft Office is installed, it produces exact 1:1 Office fidelity;
        # On Linux/Docker (or whenever LibreOffice is preferred), LibreOffice Headless runs cleanly.
        if has_ms:
            attempt_order.append("ms_office")
        if has_lo:
            attempt_order.append("libreoffice")

    if not attempt_order:
        raise NotImplementedError(
            f"No native Office rendering engine (LibreOffice or Microsoft {doc_kind.title()}) is available on this server. "
            "To guarantee original layout, fonts, charts, tables, and colors without reconstruction errors, "
            "install LibreOffice headless or run via the provided Docker deployment."
        )

    # Step 3: Execute native rendering engine(s)
    last_error = ""
    render_result: Optional[Dict[str, Any]] = None
    for eng in attempt_order:
        if eng == "ms_office":
            if progress:
                progress(40, f"Rendering via native Microsoft {doc_kind.title()}...")
            r = convert_with_ms_office(doc_kind, input_path, final_pdf, options=opts, timeout=180)
        else:
            if progress:
                progress(40, "Rendering via LibreOffice headless (isolated profile)...")
            r = convert_with_libreoffice(input_path, output_dir, timeout=180)
            if r.get("success") and r["output_path"].resolve() != final_pdf.resolve():
                r["output_path"].replace(final_pdf)
                r["output_path"] = final_pdf

        if r.get("success"):
            render_result = r
            warnings.extend(r.get("warnings", []))
            break
        last_error = r.get("error", f"{eng} conversion failed.")
        warnings.append(f"Primary engine '{eng}' failed ({last_error[:160]}); trying fallback native engine.")

    if not render_result:
        raise RuntimeError(f"Native Office-to-PDF conversion failed: {last_error}")

    # Step 4: Post-conversion integrity, page/slide count, blank-page, and text-retention validation
    if progress:
        progress(80, "Validating converted PDF integrity and content retention...")
    validation = validate_converted_pdf(input_path, final_pdf)
    if not validation["valid"]:
        raise RuntimeError(f"Post-conversion validation failed: {validation['error']}")

    warnings.extend(validation["warnings"])
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    # Preserve original base filename in output
    orig_stem = Path(opts.get("original_filename") or input_path.name).stem
    display_out_name = f"{orig_stem}.pdf"

    return {
        "output_path": final_pdf,
        "output_filename": display_out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {
            "original_filename": opts.get("original_filename") or input_path.name,
            "conversion_engine": render_result["engine"],
            "engine": render_result["engine"],
            "document_format": preflight["details"].get("format", doc_kind.title()),
            "layout_complexity": preflight["complexity"],
            "missing_fonts": preflight["fonts"]["missing_fonts"],
            "declared_fonts": preflight["fonts"]["declared_fonts"],
            "page_count": validation["page_count"],
            "expected_pages": validation["expected_pages"],
            "dimensions": validation["dimensions"],
            "blank_pages": validation["blank_pages"],
            "text_coverage_percent": validation["text_coverage_percent"],
            "pdf_valid": validation["valid"],
            "output_size_bytes": validation["size_bytes"],
            "processing_time_ms": elapsed_ms,
        },
    }

