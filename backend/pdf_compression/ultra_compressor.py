"""Engine 4: Ultra-low-size fallback using aggressive low-DPI CCITT Group 4 monochrome & ultra-low-quality JPEG."""

from pathlib import Path
from typing import Any, Dict, List

from pdf_compression.raster_compressor import run_raster_compressor


def run_ultra_compressor(
    input_path: Path,
    output_path: Path,
    expected_pages: int,
    target_bytes: int,
    min_dpi: int = 16,
    allow_monochrome: bool = True,
    allow_grayscale: bool = True,
) -> Dict[str, Any]:
    """Try progressively ultra-aggressive combinations (still preserving every page & orientation) to hit target_bytes.
    When higher passes miss target_bytes, automatically steps down below min_dpi to an ultra-low floor (6 DPI / Q1 / high-threshold CCITT G4)."""
    attempts: List[Dict[str, Any]] = []
    tmp_dir = output_path.parent / "_ultra_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Tier 1: Respect user's min_dpi first
    configs = []
    if allow_monochrome:
        for dpi in (30, 26, 22, 18):
            if dpi >= max(16, min_dpi):
                configs.append(("monochrome", dpi, 0, 175))
    if allow_grayscale:
        for dpi, q in ((34, 15), (28, 12), (24, 10), (20, 8), (16, 6)):
            if dpi >= max(16, min_dpi):
                configs.append(("grayscale", dpi, q, 0))

    # Tier 2: Emergency ultra-low-size floor (like Pi7 strict target mode) when target is still not met
    if allow_grayscale:
        for dpi, q in ((14, 6), (12, 5), (10, 5), (8, 4), (6, 4), (4, 3)):
            configs.append(("grayscale", dpi, q, 0))
    if allow_monochrome:
        for dpi, thr in ((16, 155), (14, 145), (12, 135), (10, 130), (8, 125)):
            configs.append(("monochrome", dpi, 0, thr))

    # Deduplicate while preserving order
    seen = set()
    unique_configs = []
    for c in configs:
        if c not in seen:
            seen.add(c)
            unique_configs.append(c)

    best = None
    try:
        for idx, (mode, dpi, q, thr) in enumerate(unique_configs):
            cand = tmp_dir / f"ultra_{idx}.pdf"
            res = run_raster_compressor(
                input_path,
                cand,
                expected_pages=expected_pages,
                dpi=dpi,
                jpeg_quality=q or 15,
                mode=mode,
                threshold=thr or 175,
                dither=False,
            )
            if not res.get("success"):
                continue
            sz = res["size_bytes"]
            attempts.append({"engine": res["engine"], "size_bytes": sz, "dpi": dpi, "mode": mode})
            if best is None or sz < best["size_bytes"]:
                best = res
            if sz <= target_bytes:
                best = res
                break

        if best is None:
            return {"success": False, "error": "Ultra-low-size fallback could not produce a valid PDF."}

        best["output_path"].replace(output_path)
        best["output_path"] = output_path
        best["attempts"] = attempts
        return best
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)
