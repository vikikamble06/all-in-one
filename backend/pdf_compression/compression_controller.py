"""Top-level compression controller coordinating Normal, Recommended, Extreme, and Target-Size modes."""

import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz

from pdf_compression.aggressive_compressor import run_aggressive_compressor
from pdf_compression.normal_compressor import run_normal_compressor
from pdf_compression.pdf_validator import validate_pdf
from pdf_compression.raster_compressor import run_raster_compressor
from pdf_compression.target_optimizer import optimize_for_target_size

ProgressFn = Optional[Callable[[int, str], None]]


def _fmt_bytes(b: int) -> str:
    if b < 1024:
        return f"{b} B"
    if b < 1024 * 1024:
        return f"{b / 1024:.1f} KB"
    return f"{b / (1024 * 1024):.2f} MB"


def _parse_target_bytes(options: Dict[str, Any]) -> Optional[int]:
    """Support target_size + target_unit (KB/MB/B) OR legacy target_size_kb."""
    raw_val = options.get("target_size")
    raw_unit = str(options.get("target_unit", "KB")).upper().strip()
    if raw_val is not None and str(raw_val).strip() != "":
        val = float(raw_val)
        if val <= 0:
            raise ValueError("Target size must be greater than 0.")
        mult = {"B": 1, "KB": 1024, "MB": 1024 * 1024}.get(raw_unit, 1024)
        return int(val * mult)

    raw_kb = options.get("target_size_kb")
    if raw_kb is not None and str(raw_kb).strip() != "":
        val = float(raw_kb)
        if val <= 0:
            raise ValueError("Target size must be greater than 0.")
        return int(val * 1024)
    return None


def compress_pdf_adaptive(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Main entry point for PDF compression supporting all 4 modes and exact byte-level verification."""
    start = time.perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "compressed.pdf"

    # Read original PDF properties
    with fitz.open(str(input_path)) as src:
        if src.is_encrypted:
            pw = options.get("password")
            if not pw or not src.authenticate(pw):
                raise ValueError("This PDF is password-protected. Please provide the password.")
        orig_pages = src.page_count
        if orig_pages == 0:
            raise ValueError("The PDF contains no pages.")
    original_size = input_path.stat().st_size

    # Normalize mode: normal | recommended | extreme | target_size
    raw_mode = str(options.get("mode") or options.get("level") or "recommended").lower().strip()
    if raw_mode == "low":
        mode = "normal"
    elif raw_mode in ("normal", "recommended", "extreme", "target_size"):
        mode = raw_mode
    else:
        mode = "recommended"

    target_bytes = _parse_target_bytes(options)
    if target_bytes is not None and mode != "extreme":
        # Any explicit target size activates adaptive TARGET SIZE controller unless caller chose extreme
        mode = "target_size"

    # Per-mode intelligent defaults (never block rasterization in extreme/target_size)
    is_aggressive_mode = mode in ("extreme", "target_size")
    allow_rasterization = bool(options.get("allow_rasterization", is_aggressive_mode))
    allow_grayscale = bool(options.get("allow_grayscale", is_aggressive_mode))
    allow_monochrome = bool(options.get("allow_monochrome", is_aggressive_mode))
    preserve_searchable_text = bool(options.get("preserve_searchable_text", not is_aggressive_mode))
    strip_metadata = bool(options.get("strip_metadata", True))
    min_dpi = max(6, min(150, int(options.get("min_dpi", 16 if is_aggressive_mode else 72))))

    custom_quality = options.get("jpeg_quality")
    custom_dpi = options.get("image_dpi")

    warnings: List[str] = []
    res: Dict[str, Any]

    if mode == "target_size" and target_bytes is not None:
        res = optimize_for_target_size(
            input_path=input_path,
            output_path=out_path,
            expected_pages=orig_pages,
            target_bytes=target_bytes,
            allow_rasterization=allow_rasterization,
            allow_grayscale=allow_grayscale,
            allow_monochrome=allow_monochrome,
            preserve_searchable_text=preserve_searchable_text,
            min_dpi=min_dpi,
            strip_metadata=strip_metadata,
            progress=progress,
        )
    elif mode == "extreme":
        if progress:
            progress(25, "Running aggressive image & font compression...")
        # Run aggressive + grayscale raster + monochrome CCITT G4 and pick smallest valid output
        cands = []
        r_agg = run_aggressive_compressor(
            input_path, output_dir / "_ex_agg.pdf", orig_pages,
            jpeg_quality=int(custom_quality or 30),
            max_image_dim=int((int(custom_dpi or 80)) * 10),
            grayscale_images=allow_grayscale,
            strip_metadata=strip_metadata,
            subset_fonts=True,
            strip_structure_tree=True,
        )
        if r_agg.get("success"):
            cands.append(r_agg)

        if allow_rasterization and not preserve_searchable_text:
            if allow_grayscale:
                if progress:
                    progress(55, "Running grayscale rasterization...")
                r_gray = run_raster_compressor(
                    input_path, output_dir / "_ex_gray.pdf", orig_pages,
                    dpi=max(min_dpi, int(custom_dpi or 60)),
                    jpeg_quality=int(custom_quality or 28),
                    mode="grayscale",
                )
                if r_gray.get("success"):
                    cands.append(r_gray)
            if allow_monochrome:
                if progress:
                    progress(75, "Running 1-bit CCITT Group 4 monochrome compression...")
                r_mono = run_raster_compressor(
                    input_path, output_dir / "_ex_mono.pdf", orig_pages,
                    dpi=max(min_dpi, int(custom_dpi or 72)),
                    mode="monochrome",
                    threshold=188,
                )
                if r_mono.get("success"):
                    cands.append(r_mono)

        if not cands:
            raise RuntimeError("Extreme compression failed to produce a valid PDF.")
        res = min(cands, key=lambda c: c["size_bytes"])
        res["output_path"].replace(out_path)
        res["output_path"] = out_path
        for c in cands:
            if c["output_path"] != out_path:
                c["output_path"].unlink(missing_ok=True)
    elif mode == "normal":
        if progress:
            progress(40, "Running normal lossless PDF optimization...")
        res = run_normal_compressor(
            input_path, out_path, orig_pages,
            strip_metadata=strip_metadata, subset_fonts=True, gs_preset="/printer", gs_dpi=int(custom_dpi or 200),
        )
    else:
        # recommended
        if progress:
            progress(40, "Running balanced compression...")
        res = run_aggressive_compressor(
            input_path, out_path, orig_pages,
            jpeg_quality=int(custom_quality or 65),
            max_image_dim=int((int(custom_dpi or 150)) * 10),
            grayscale_images=False,
            strip_metadata=strip_metadata,
            subset_fonts=True,
            strip_structure_tree=False,
        )

    if not res.get("success"):
        raise RuntimeError(res.get("error") or "Compression failed.")

    # Never silently return a file larger than the original unless already optimal
    actual_bytes = out_path.stat().st_size
    if actual_bytes > original_size:
        out_path.write_bytes(input_path.read_bytes())
        actual_bytes = original_size
        warnings.append("This PDF is already maximally compact; returning the original valid file unchanged.")

    # Final independent validation check (byte size, page count, dimensions, qpdf --check when installed)
    validation = validate_pdf(out_path, expected_pages=orig_pages, check_text_layer=True)
    if not validation["valid"]:
        raise RuntimeError(f"Final PDF validation failed: {validation['error']}")

    reduction_pct = round(((original_size - actual_bytes) / original_size) * 100, 1) if original_size > 0 else 0.0
    target_met = (actual_bytes <= target_bytes) if target_bytes is not None else True

    if res.get("rasterized"):
        warnings.append(
            "Extreme/Target-Size rasterization was applied to maximize compression. "
            "Pages are preserved, but text inside the output PDF may not be selectable or searchable."
        )

    if target_bytes is not None and not target_met:
        per_page_kb = (actual_bytes / 1024.0) / max(1, orig_pages)
        warnings.append(
            f"Reached practical ultra-low-size limit: requested {_fmt_bytes(target_bytes)}, "
            f"smallest valid {orig_pages}-page PDF achieved is {_fmt_bytes(actual_bytes)} (~{per_page_kb:.1f} KB/page) "
            f"without dropping pages or corrupting the document."
        )

    elapsed_ms = int((time.perf_counter() - start) * 1000)

    return {
        "output_path": out_path,
        "output_filename": "compressed.pdf",
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {
            "original_size_bytes": original_size,
            "compressed_size_bytes": actual_bytes,
            "actual_size_bytes": actual_bytes,
            "reduction_percent": reduction_pct,
            "compression_level": mode,
            "compression_mode": mode,
            "target_size_bytes": target_bytes,
            "target_met": target_met,
            "engine": res.get("engine"),
            "rasterized": bool(res.get("rasterized", False)),
            "text_searchable": bool(validation.get("text_searchable", False)),
            "original_page_count": orig_pages,
            "page_count": validation["page_count"],
            "pdf_valid": validation["valid"],
            "qpdf_checked": validation["qpdf_checked"],
            "qpdf_passed": validation["qpdf_passed"],
            "attempts": res.get("trace", []),
            "processing_time_ms": elapsed_ms,
        },
    }
