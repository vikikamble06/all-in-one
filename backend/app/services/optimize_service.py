"""Optimize PDF service: compression (including iterative target-size), repair, and OCR."""

import io
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import fitz
from PIL import Image

from app.services.utils import (
    ProcessingError,
    find_binary,
    format_bytes,
    open_pdf_checked,
    run_subprocess_safe,
    verify_pdf_output,
)

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def _compress_with_ghostscript(
    input_path: Path, output_path: Path, preset: str, image_dpi: int
) -> bool:
    gs = find_binary("gs", "gswin64c", "gswin32c")
    if not gs:
        return False
    pdf_settings = {
        "low": "/printer",
        "recommended": "/ebook",
        "extreme": "/screen",
    }.get(preset, "/ebook")
    cmd = [
        gs,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS={pdf_settings}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        "-dDetectDuplicateImages=true",
        "-dCompressFonts=true",
        "-dDownsampleColorImages=true",
        f"-dColorImageResolution={image_dpi}",
        "-dDownsampleGrayImages=true",
        f"-dGrayImageResolution={image_dpi}",
        "-dDownsampleMonoImages=true",
        f"-dMonoImageResolution={max(image_dpi, 150)}",
        f"-sOutputFile={output_path}",
        str(input_path),
    ]
    res = run_subprocess_safe(cmd, timeout=180)
    return res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0


def _optimize_with_pikepdf(input_path: Path, output_path: Path) -> bool:
    """Apply lossless stream recompression and object stream generation via pikepdf."""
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


def _recompress_pdf_pymupdf(
    input_path: Path,
    output_path: Path,
    jpeg_quality: int,
    max_dpi_dim: int,
    strip_metadata: bool = True,
    grayscale: bool = False,
    subset_fonts: bool = True,
    strip_structure_tree: bool = False,
) -> Tuple[int, int]:
    """Recompress embedded images, subset embedded fonts, and optimize PDF streams with PyMuPDF + Pillow + pikepdf."""
    doc = open_pdf_checked(input_path)
    processed_xrefs = set()
    images_optimized = 0

    try:
        if strip_metadata:
            doc.set_metadata({})
            try:
                doc.del_xml_metadata()
            except Exception:
                pass

        for page in doc:
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                if xref in processed_xrefs:
                    continue
                processed_xrefs.add(xref)
                try:
                    base = doc.extract_image(xref)
                    if not base or not base.get("image"):
                        continue
                    orig_bytes = base["image"]
                    orig_w, orig_h = base.get("width", 0), base.get("height", 0)
                    # Skip tiny icons/masks
                    if orig_w < 32 or orig_h < 32:
                        continue
                    # Skip soft-masked images to preserve transparency safely
                    if img_info[1] != 0:
                        continue

                    with Image.open(io.BytesIO(orig_bytes)) as pil_img:
                        if pil_img.mode in ("RGBA", "LA", "P") and "transparency" in pil_img.info:
                            continue
                        work = pil_img.convert("L" if grayscale else "RGB")
                        # Downscale if larger than max dimension
                        if max_dpi_dim > 0 and max(work.size) > max_dpi_dim:
                            ratio = max_dpi_dim / float(max(work.size))
                            new_size = (max(1, int(work.size[0] * ratio)), max(1, int(work.size[1] * ratio)))
                            work = work.resize(new_size, Image.Resampling.LANCZOS)

                        buf = io.BytesIO()
                        work.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
                        new_bytes = buf.getvalue()
                        if len(new_bytes) < len(orig_bytes):
                            page.replace_image(xref, stream=new_bytes)
                            images_optimized += 1
                except Exception:
                    continue

        # Strip unused embedded font glyphs (major lossless win for text/font-heavy PDFs)
        if subset_fonts:
            try:
                doc.subset_fonts()
            except Exception:
                pass

        # In aggressive / target-size passes, drop heavy accessibility tag trees (keeps visible & searchable text)
        if strip_structure_tree:
            try:
                root = doc.pdf_catalog()
                for key in ("StructTreeRoot", "MarkInfo", "PieceInfo", "Lang", "Metadata"):
                    try:
                        doc.xref_set_key(root, key, "null")
                    except Exception:
                        pass
                for pg in doc:
                    try:
                        doc.xref_set_key(pg.xref, "StructParents", "null")
                    except Exception:
                        pass
            except Exception:
                pass

        doc.save(
            str(output_path),
            garbage=4,
            deflate=True,
            clean=True,
            use_objstms=1,
            deflate_images=True,
            deflate_fonts=True,
        )
    finally:
        doc.close()

    # Optional lossless pikepdf pass: keep whichever is smaller and valid
    pike_tmp = output_path.with_suffix(".pike.pdf")
    if _optimize_with_pikepdf(output_path, pike_tmp):
        try:
            verify_pdf_output(pike_tmp)
            if pike_tmp.stat().st_size < output_path.stat().st_size:
                pike_tmp.replace(output_path)
            else:
                pike_tmp.unlink(missing_ok=True)
        except Exception:
            pike_tmp.unlink(missing_ok=True)
    else:
        pike_tmp.unlink(missing_ok=True)

    pages, size_bytes = verify_pdf_output(output_path)
    return pages, size_bytes


def compress_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Compress PDF using the 4-engine adaptive controller (Normal, Recommended, Extreme, Target Size)."""
    from pdf_compression.compression_controller import compress_pdf_adaptive

    try:
        return compress_pdf_adaptive(input_path, output_dir, options, progress=progress)
    except ValueError as exc:
        raise ProcessingError(str(exc), status_code=400)
    except RuntimeError as exc:
        raise ProcessingError(str(exc), status_code=500)


def repair_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Validate PDF structure and attempt repair using qpdf (if installed) and PyMuPDF reconstruction."""
    out_name = "repaired.pdf"
    out_path = output_dir / out_name
    warnings: List[str] = []
    engine_used = "pymupdf"

    _emit(progress, 20, "Inspecting PDF structure for errors...")
    qpdf = find_binary("qpdf")
    if qpdf:
        _emit(progress, 40, "Attempting structural repair with qpdf...")
        res = run_subprocess_safe([qpdf, "--replace-input" if False else "--warning-exit-0", str(input_path), str(out_path)])
        if out_path.exists() and out_path.stat().st_size > 0:
            try:
                pages, size_bytes = verify_pdf_output(out_path)
                engine_used = "qpdf"
                if res.stderr.strip():
                    warnings.append(f"Repair notes: {res.stderr.strip()[:300]}")
                return {
                    "output_path": out_path,
                    "output_filename": out_name,
                    "output_mime_type": "application/pdf",
                    "warnings": warnings,
                    "metadata": {
                        "engine": engine_used,
                        "recovered_pages": pages,
                        "output_size_bytes": size_bytes,
                        "status": "repaired",
                    },
                }
            except Exception:
                out_path.unlink(missing_ok=True)

    # PyMuPDF recovery: rebuild PDF object tree and garbage-collect broken xrefs
    _emit(progress, 55, "Rebuilding PDF cross-reference table and object stream...")
    try:
        doc = fitz.open(str(input_path))
        if doc.is_encrypted:
            pw = options.get("password")
            if not pw or not doc.authenticate(pw):
                doc.close()
                raise ProcessingError("Encrypted PDF requires the correct password before repair.", status_code=422)
        recovered = fitz.open()
        unrecovered_pages: List[int] = []
        for i in range(doc.page_count):
            try:
                recovered.insert_pdf(doc, from_page=i, to_page=i)
            except Exception:
                unrecovered_pages.append(i + 1)
        doc.close()

        if recovered.page_count == 0:
            recovered.close()
            raise ProcessingError("PDF is too severely damaged to recover any readable pages.")

        if unrecovered_pages:
            warnings.append(f"Could not recover page(s): {unrecovered_pages}")

        recovered.save(str(out_path), garbage=4, deflate=True, clean=True)
        recovered.close()
        pages, size_bytes = verify_pdf_output(out_path)
        return {
            "output_path": out_path,
            "output_filename": out_name,
            "output_mime_type": "application/pdf",
            "warnings": warnings,
            "metadata": {
                "engine": engine_used,
                "recovered_pages": pages,
                "unrecovered_pages": unrecovered_pages,
                "output_size_bytes": size_bytes,
                "status": "repaired",
            },
        }
    except ProcessingError:
        raise
    except Exception as exc:
        raise ProcessingError(f"Unable to repair this PDF file: {exc}")


def ocr_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Run OCR on a scanned PDF using OCRmyPDF or Tesseract when available."""
    language = str(options.get("language", "eng")).strip() or "eng"
    # Validate language code to prevent CLI argument injection
    import re
    if not re.fullmatch(r"[a-zA-Z0-9_+]{2,24}", language):
        raise ProcessingError("Invalid OCR language code.")

    out_name = "searchable_ocr.pdf"
    out_path = output_dir / out_name
    warnings: List[str] = []

    _emit(progress, 15, "Checking OCR engine availability...")
    ocrmypdf_bin = find_binary("ocrmypdf")
    tesseract_bin = find_binary("tesseract")

    if ocrmypdf_bin:
        _emit(progress, 35, f"Running OCRmyPDF ({language})...")
        cmd = [
            ocrmypdf_bin,
            "--skip-text",
            "--language", language,
            "--optimize", "1",
            str(input_path),
            str(out_path),
        ]
        res = run_subprocess_safe(cmd, timeout=240)
        if res.returncode == 0 and out_path.exists():
            pages, size_bytes = verify_pdf_output(out_path)
            with fitz.open(str(out_path)) as doc:
                extracted_text = "\n\n".join(p.get_text("text") for p in doc)
            text_path = output_dir / "extracted_text.txt"
            text_path.write_text(extracted_text, encoding="utf-8")
            warnings.append("OCR accuracy depends on scan resolution, skew, and font clarity. Please review recognized text.")
            return {
                "output_path": out_path,
                "output_filename": out_name,
                "output_mime_type": "application/pdf",
                "warnings": warnings,
                "metadata": {
                    "engine": "ocrmypdf",
                    "language": language,
                    "page_count": pages,
                    "characters_recognized": len(extracted_text),
                    "text_preview": extracted_text[:1500],
                    "output_size_bytes": size_bytes,
                },
            }
        raise ProcessingError(f"OCRmyPDF failed: {res.stderr.strip()[:400]}")

    if tesseract_bin:
        _emit(progress, 30, f"Running Tesseract OCR page by page ({language})...")
        src = open_pdf_checked(input_path, password=options.get("password"))
        merged = fitz.open()
        text_parts: List[str] = []
        tmp_dir = output_dir / "_ocr_tmp"
        tmp_dir.mkdir(exist_ok=True)
        try:
            for i in range(src.page_count):
                page = src[i]
                pix = page.get_pixmap(dpi=200)
                img_path = tmp_dir / f"page_{i}.png"
                pix.save(str(img_path))
                pdf_base = tmp_dir / f"page_{i}"
                res = run_subprocess_safe([tesseract_bin, str(img_path), str(pdf_base), "-l", language, "pdf"], timeout=90)
                if res.returncode != 0:
                    raise ProcessingError(f"Tesseract failed on page {i + 1}: {res.stderr.strip()[:250]}")
                with fitz.open(str(pdf_base) + ".pdf") as ocr_page_pdf:
                    merged.insert_pdf(ocr_page_pdf)
                    text_parts.append(ocr_page_pdf[0].get_text("text"))
                _emit(progress, 30 + int(((i + 1) / src.page_count) * 60), f"OCR page {i + 1}/{src.page_count}...")
        finally:
            src.close()
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)

        merged.save(str(out_path), garbage=3, deflate=True)
        merged.close()
        pages, size_bytes = verify_pdf_output(out_path)
        full_text = "\n\n".join(text_parts)
        warnings.append("OCR accuracy depends on scan clarity. Verify critical text manually.")
        return {
            "output_path": out_path,
            "output_filename": out_name,
            "output_mime_type": "application/pdf",
            "warnings": warnings,
            "metadata": {
                "engine": "tesseract",
                "language": language,
                "page_count": pages,
                "characters_recognized": len(full_text),
                "text_preview": full_text[:1500],
                "output_size_bytes": size_bytes,
            },
        }

    # Check if the PDF already contains embedded selectable text so we can honestly report status
    src = open_pdf_checked(input_path, password=options.get("password"))
    existing_text = "\n".join(p.get_text("text").strip() for p in src).strip()
    page_count = src.page_count
    src.close()

    raise ProcessingError(
        "Tesseract OCR / OCRmyPDF is not installed on this local host. "
        "Run via the provided Docker setup (which includes Tesseract + OCRmyPDF) or install Tesseract OCR locally to process scanned PDFs."
        + (f" (Note: this {page_count}-page PDF already contains {len(existing_text)} characters of embedded text.)" if existing_text else ""),
        status_code=501,
    )

