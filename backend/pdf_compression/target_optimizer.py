"""Adaptive target-size optimizer using binary/ladder search over Engine 1 -> 2 -> 3 -> 4."""

import shutil
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pdf_compression.aggressive_compressor import run_aggressive_compressor
from pdf_compression.normal_compressor import run_normal_compressor
from pdf_compression.raster_compressor import run_raster_compressor
from pdf_compression.ultra_compressor import run_ultra_compressor

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def optimize_for_target_size(
    input_path: Path,
    output_path: Path,
    expected_pages: int,
    target_bytes: int,
    allow_rasterization: bool = True,
    allow_grayscale: bool = True,
    allow_monochrome: bool = True,
    preserve_searchable_text: bool = False,
    min_dpi: int = 24,
    strip_metadata: bool = True,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Always work from the clean original input and pick the highest-quality valid PDF <= target_bytes,
    or the smallest valid PDF achieved if the absolute technical floor exceeds target_bytes."""
    work_dir = output_path.parent / "_opt_candidates"
    work_dir.mkdir(parents=True, exist_ok=True)
    trace: List[Dict[str, Any]] = []
    valid_results: List[Dict[str, Any]] = []

    def _record(res: Dict[str, Any], stage: str) -> bool:
        if not res.get("success"):
            trace.append({"stage": stage, "success": False, "error": res.get("error")})
            return False
        sz = res["size_bytes"]
        trace.append({"stage": stage, "engine": res["engine"], "size_bytes": sz, "target_met": sz <= target_bytes})
        valid_results.append(res)
        return sz <= target_bytes

    try:
        # ---- ATTEMPT 1: Normal lossless optimization (preserves vector text & fonts) ----
        _emit(progress, 15, "Attempt 1: Running normal PDF optimization...")
        r1 = run_normal_compressor(input_path, work_dir / "eng1.pdf", expected_pages, strip_metadata=strip_metadata, subset_fonts=True)
        if _record(r1, "normal"):
            return _finalize(r1, output_path, trace, target_bytes)

        # ---- ATTEMPT 2: Aggressive image compression + tag stripping (still keeps searchable text) ----
        _emit(progress, 30, "Attempt 2: Running aggressive image & font compression...")
        r2 = run_aggressive_compressor(
            input_path,
            work_dir / "eng2.pdf",
            expected_pages,
            jpeg_quality=35,
            max_image_dim=900,
            grayscale_images=allow_grayscale,
            strip_metadata=strip_metadata,
            subset_fonts=True,
            strip_structure_tree=True,
        )
        if _record(r2, "aggressive"):
            return _finalize(r2, output_path, trace, target_bytes)

        # If caller explicitly forbade rasterization OR demanded searchable text, stop here honestly
        if not allow_rasterization or preserve_searchable_text:
            return _finalize_best(valid_results, output_path, trace, target_bytes)

        # ---- ATTEMPT 3: Adaptive Grayscale JPEG Rasterization (binary search over DPI/quality ladder) ----
        if allow_grayscale:
            _emit(progress, 48, "Attempt 3: Rasterizing pages to grayscale JPEG...")
            gray_ladder = [
                (110, 52),
                (96, 44),
                (82, 36),
                (72, 30),
                (60, 26),
                (50, 22),
                (40, 18),
            ]
            # Filter out DPI below min_dpi
            gray_ladder = [g for g in gray_ladder if g[0] >= max(16, min_dpi)]
            best_gray_under = None
            lo, hi = 0, len(gray_ladder) - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                dpi, q = gray_ladder[mid]
                _emit(progress, 48 + int((mid / max(1, len(gray_ladder))) * 15), f"Grayscale raster pass: {dpi} DPI, Q{q}...")
                cand_path = work_dir / f"gray_{dpi}_{q}.pdf"
                rg = run_raster_compressor(input_path, cand_path, expected_pages, dpi=dpi, jpeg_quality=q, mode="grayscale")
                if _record(rg, f"raster_gray_{dpi}dpi_q{q}"):
                    best_gray_under = rg
                    # Try higher quality (smaller index) to get best legible quality still <= target
                    hi = mid - 1
                else:
                    # Need smaller size (larger index)
                    lo = mid + 1
            if best_gray_under is not None:
                return _finalize(best_gray_under, output_path, trace, target_bytes)

        # ---- ATTEMPT 4: Adaptive 1-bit Monochrome CCITT Group 4 Rasterization (binary search!) ----
        if allow_monochrome:
            _emit(progress, 68, "Attempt 4: Running 1-bit CCITT Group 4 monochrome compression...")
            # Ordered from highest quality (largest) to lowest DPI (smallest)
            mono_dpis = [d for d in (150, 120, 96, 80, 72, 60, 52, 44, 36, 30) if d >= max(16, min_dpi)]
            best_mono_under = None
            lo, hi = 0, len(mono_dpis) - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                dpi = mono_dpis[mid]
                _emit(progress, 68 + int((mid / max(1, len(mono_dpis))) * 15), f"Monochrome CCITT G4 pass: {dpi} DPI...")
                cand_path = work_dir / f"mono_{dpi}.pdf"
                rm = run_raster_compressor(input_path, cand_path, expected_pages, dpi=dpi, mode="monochrome", threshold=188)
                if _record(rm, f"raster_mono_{dpi}dpi"):
                    best_mono_under = rm
                    # Try sharper higher DPI still <= target
                    hi = mid - 1
                else:
                    # Try lower DPI
                    lo = mid + 1
            if best_mono_under is not None:
                return _finalize(best_mono_under, output_path, trace, target_bytes)

        # ---- ATTEMPT 5: Ultra-low-size fallback ----
        _emit(progress, 86, "Attempt 5: Running ultra-low-size fallback...")
        ru = run_ultra_compressor(
            input_path,
            work_dir / "eng4_ultra.pdf",
            expected_pages=expected_pages,
            target_bytes=target_bytes,
            min_dpi=min_dpi,
            allow_monochrome=allow_monochrome,
            allow_grayscale=allow_grayscale,
        )
        _record(ru, "ultra_fallback")

        return _finalize_best(valid_results, output_path, trace, target_bytes)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _finalize(res: Dict[str, Any], output_path: Path, trace: List[Dict[str, Any]], target_bytes: int) -> Dict[str, Any]:
    res["output_path"].replace(output_path)
    res["output_path"] = output_path
    res["trace"] = trace
    res["target_bytes"] = target_bytes
    res["target_met"] = res["size_bytes"] <= target_bytes
    return res


def _finalize_best(valid_results: List[Dict[str, Any]], output_path: Path, trace: List[Dict[str, Any]], target_bytes: int) -> Dict[str, Any]:
    if not valid_results:
        return {"success": False, "error": "No compression engine produced a valid PDF.", "trace": trace}
    under = [r for r in valid_results if r["size_bytes"] <= target_bytes]
    chosen = max(under, key=lambda r: r["size_bytes"]) if under else min(valid_results, key=lambda r: r["size_bytes"])
    return _finalize(chosen, output_path, trace, target_bytes)
