"""Engine 1: Normal lossless/near-lossless PDF optimization (Ghostscript, qpdf, pikepdf, font subset, metadata cleanup)."""

import subprocess
from pathlib import Path
from typing import Dict, Any

import fitz

from pdf_compression.pdf_validator import find_system_binary, validate_pdf


def optimize_with_pikepdf(input_path: Path, output_path: Path) -> bool:
    try:
        import pikepdf

        with pikepdf.open(str(input_path)) as pdf:
            pdf.remove_unreferenced_resources()
            pdf.save(
                str(output_path),
                compress_streams=True,
                recompress_flate=True,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
            )
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception:
        return False


def _optimize_with_qpdf(input_path: Path, output_path: Path) -> bool:
    qpdf = find_system_binary("qpdf")
    if not qpdf:
        return False
    cmd = [
        qpdf,
        "--object-streams=generate",
        "--recompress-flate",
        "--compression-level=9",
        "--stream-data=compress",
        "--warning-exit-0",
        str(input_path),
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120, shell=False, check=False)
    return output_path.exists() and output_path.stat().st_size > 0 and res.returncode in (0, 3)


def _optimize_with_ghostscript(input_path: Path, output_path: Path, preset: str = "/printer", dpi: int = 200) -> bool:
    gs = find_system_binary("gs", "gswin64c", "gswin32c")
    if not gs:
        return False
    cmd = [
        gs,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.5",
        f"-dPDFSETTINGS={preset}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        "-dDetectDuplicateImages=true",
        "-dCompressFonts=true",
        "-dSubsetFonts=true",
        "-dDownsampleColorImages=true",
        f"-dColorImageResolution={dpi}",
        "-dDownsampleGrayImages=true",
        f"-dGrayImageResolution={dpi}",
        "-dDownsampleMonoImages=true",
        f"-dMonoImageResolution={max(dpi, 150)}",
        f"-sOutputFile={output_path}",
        str(input_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, shell=False, check=False)
    return res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0


def run_normal_compressor(
    input_path: Path,
    output_path: Path,
    expected_pages: int,
    strip_metadata: bool = True,
    subset_fonts: bool = True,
    gs_preset: str = "/printer",
    gs_dpi: int = 200,
) -> Dict[str, Any]:
    """Run lossless/structural PDF optimization preserving text, fonts (subset), and visual appearance."""
    candidates = []

    # Candidate A: PyMuPDF subset + object streams + deflate
    py_cand = output_path.with_suffix(".norm_py.pdf")
    try:
        doc = fitz.open(str(input_path))
        if strip_metadata:
            doc.set_metadata({})
            try:
                doc.del_xml_metadata()
            except Exception:
                pass
        if subset_fonts:
            try:
                doc.subset_fonts()
            except Exception:
                pass
        doc.save(
            str(py_cand),
            garbage=4,
            deflate=True,
            clean=True,
            use_objstms=1,
            deflate_images=True,
            deflate_fonts=True,
        )
        doc.close()
        val = validate_pdf(py_cand, expected_pages=expected_pages, check_text_layer=True)
        if val["valid"]:
            candidates.append((val["size_bytes"], py_cand, "normal_pymupdf", val))
    except Exception:
        pass

    # Candidate B: pikepdf recompress on top of PyMuPDF output
    if py_cand.exists():
        pk_cand = output_path.with_suffix(".norm_pk.pdf")
        if optimize_with_pikepdf(py_cand, pk_cand):
            val = validate_pdf(pk_cand, expected_pages=expected_pages, check_text_layer=True)
            if val["valid"]:
                candidates.append((val["size_bytes"], pk_cand, "normal_pymupdf+pikepdf", val))

    # Candidate C: qpdf object streams (when installed)
    qp_cand = output_path.with_suffix(".norm_qp.pdf")
    if _optimize_with_qpdf(py_cand if py_cand.exists() else input_path, qp_cand):
        val = validate_pdf(qp_cand, expected_pages=expected_pages, check_text_layer=True)
        if val["valid"]:
            candidates.append((val["size_bytes"], qp_cand, "normal_qpdf", val))

    # Candidate D: Ghostscript (when installed)
    gs_cand = output_path.with_suffix(".norm_gs.pdf")
    if _optimize_with_ghostscript(input_path, gs_cand, preset=gs_preset, dpi=gs_dpi):
        val = validate_pdf(gs_cand, expected_pages=expected_pages, check_text_layer=True)
        if val["valid"]:
            candidates.append((val["size_bytes"], gs_cand, "normal_ghostscript", val))

    if not candidates:
        return {"success": False, "error": "Normal optimization produced no valid candidate."}

    candidates.sort(key=lambda x: x[0])
    best_size, best_path, engine_name, best_val = candidates[0]
    best_path.replace(output_path)

    for _, p, _, _ in candidates:
        if p.exists() and p != output_path:
            p.unlink(missing_ok=True)
    for tmp in (py_cand, qp_cand, gs_cand):
        tmp.unlink(missing_ok=True)

    return {
        "success": True,
        "engine": engine_name,
        "output_path": output_path,
        "size_bytes": best_size,
        "validation": best_val,
        "text_preserved": best_val["text_searchable"],
        "rasterized": False,
        "details": {"subset_fonts": subset_fonts, "strip_metadata": strip_metadata},
    }
