"""Organize PDF service: merge, split, remove pages, extract pages, organize, scan to PDF."""

import io
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter

from app.services.utils import (
    ProcessingError,
    open_pdf_checked,
    parse_page_ranges,
    parse_range_groups,
    verify_pdf_output,
)

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def merge_pdfs(
    input_paths: List[Path],
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if len(input_paths) < 2:
        raise ProcessingError("Please upload at least 2 PDF files to merge.")

    _emit(progress, 10, "Validating uploaded PDFs...")
    merged = fitz.open()
    warnings: List[str] = []
    total_files = len(input_paths)

    for idx, p in enumerate(input_paths):
        src = open_pdf_checked(p, password=options.get("password"))
        try:
            merged.insert_pdf(src)
        finally:
            src.close()
        pct = 10 + int(((idx + 1) / total_files) * 70)
        _emit(progress, pct, f"Merged file {idx + 1} of {total_files}...")

    output_name = "merged.pdf"
    output_path = output_dir / output_name
    _emit(progress, 88, "Saving merged PDF...")
    merged.save(str(output_path), garbage=3, deflate=True)
    merged.close()

    pages, size_bytes = verify_pdf_output(output_path)
    return {
        "output_path": output_path,
        "output_filename": output_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {
            "source_file_count": total_files,
            "total_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }


def split_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    mode = options.get("mode", "all")  # all | ranges | equal_groups | extract | custom
    src = open_pdf_checked(input_path, password=options.get("password"))
    total_pages = src.page_count
    _emit(progress, 15, f"Loaded PDF with {total_pages} pages...")

    groups: List[List[int]] = []
    if mode == "all":
        groups = [[i] for i in range(total_pages)]
    elif mode in ("ranges", "custom"):
        range_str = str(options.get("ranges", "")).strip()
        groups = parse_range_groups(range_str, total_pages)
    elif mode == "extract":
        range_str = str(options.get("ranges", "")).strip()
        pages = parse_page_ranges(range_str, total_pages)
        groups = [pages]
    elif mode == "equal_groups":
        group_size = int(options.get("group_size", 1))
        if group_size < 1:
            src.close()
            raise ProcessingError("Group size must be at least 1.")
        groups = [list(range(i, min(i + group_size, total_pages))) for i in range(0, total_pages, group_size)]
    else:
        src.close()
        raise ProcessingError(f"Unsupported split mode: '{mode}'.")

    warnings: List[str] = []
    if len(groups) == 1:
        # Output single PDF directly
        out_doc = fitz.open()
        for p_idx in groups[0]:
            out_doc.insert_pdf(src, from_page=p_idx, to_page=p_idx)
        src.close()
        out_name = "split_pages.pdf"
        out_path = output_dir / out_name
        out_doc.save(str(out_path), garbage=3, deflate=True)
        out_doc.close()
        pages, size_bytes = verify_pdf_output(out_path)
        return {
            "output_path": out_path,
            "output_filename": out_name,
            "output_mime_type": "application/pdf",
            "warnings": warnings,
            "metadata": {"split_count": 1, "total_pages": pages, "output_size_bytes": size_bytes},
        }

    # Multiple output PDFs -> ZIP archive
    zip_name = "split_pdfs.zip"
    zip_path = output_dir / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, g in enumerate(groups):
            out_doc = fitz.open()
            for p_idx in g:
                out_doc.insert_pdf(src, from_page=p_idx, to_page=p_idx)
            pdf_bytes = out_doc.tobytes(garbage=3, deflate=True)
            out_doc.close()
            first_p, last_p = g[0] + 1, g[-1] + 1
            entry_name = f"part_{idx + 1:03d}_pages_{first_p}.pdf" if first_p == last_p else f"part_{idx + 1:03d}_pages_{first_p}-{last_p}.pdf"
            zf.writestr(entry_name, pdf_bytes)
            pct = 20 + int(((idx + 1) / len(groups)) * 70)
            _emit(progress, pct, f"Created split part {idx + 1} of {len(groups)}...")

    src.close()
    return {
        "output_path": zip_path,
        "output_filename": zip_name,
        "output_mime_type": "application/zip",
        "warnings": warnings,
        "metadata": {
            "split_count": len(groups),
            "source_pages": total_pages,
            "output_size_bytes": zip_path.stat().st_size,
        },
    }


def remove_pages(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    src = open_pdf_checked(input_path, password=options.get("password"))
    total_pages = src.page_count
    pages_to_remove = set(parse_page_ranges(str(options.get("pages", "")), total_pages))
    keep_pages = [i for i in range(total_pages) if i not in pages_to_remove]

    if not keep_pages:
        src.close()
        raise ProcessingError("Cannot remove all pages from the document. At least one page must remain.")

    _emit(progress, 40, f"Removing {len(pages_to_remove)} page(s)...")
    out_doc = fitz.open()
    for p_idx in keep_pages:
        out_doc.insert_pdf(src, from_page=p_idx, to_page=p_idx)
    src.close()

    out_name = "pages_removed.pdf"
    out_path = output_dir / out_name
    out_doc.save(str(out_path), garbage=3, deflate=True)
    out_doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {
            "original_pages": total_pages,
            "removed_count": len(pages_to_remove),
            "remaining_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }


def extract_pages(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    src = open_pdf_checked(input_path, password=options.get("password"))
    total_pages = src.page_count
    pages_to_keep = parse_page_ranges(str(options.get("pages", "")), total_pages)

    _emit(progress, 40, f"Extracting {len(pages_to_keep)} page(s)...")
    out_doc = fitz.open()
    for p_idx in pages_to_keep:
        out_doc.insert_pdf(src, from_page=p_idx, to_page=p_idx)
    src.close()

    out_name = "extracted_pages.pdf"
    out_path = output_dir / out_name
    out_doc.save(str(out_path), garbage=3, deflate=True)
    out_doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {
            "original_pages": total_pages,
            "extracted_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }


def organize_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Rearrange, rotate, duplicate, or delete pages based on an explicit instructions list.
    options['pages_order']: list of dicts like [{"page": 1, "rotation": 90}, ...] (1-indexed page numbers).
    """
    src = open_pdf_checked(input_path, password=options.get("password"))
    total_pages = src.page_count
    page_items = options.get("pages_order")

    if not page_items or not isinstance(page_items, list):
        src.close()
        raise ProcessingError("Please provide at least one page in the organized sequence.")

    _emit(progress, 25, f"Rebuilding document with {len(page_items)} page(s)...")
    out_doc = fitz.open()
    for idx, item in enumerate(page_items):
        if isinstance(item, int):
            p_num, rotation = item, 0
        else:
            p_num = int(item.get("page", 0))
            rotation = int(item.get("rotation", 0)) % 360
        if p_num < 1 or p_num > total_pages:
            out_doc.close()
            src.close()
            raise ProcessingError(f"Page {p_num} is out of range (1-{total_pages}).")
        out_doc.insert_pdf(src, from_page=p_num - 1, to_page=p_num - 1)
        if rotation in (90, 180, 270):
            page = out_doc[-1]
            page.set_rotation((page.rotation + rotation) % 360)
        if idx % 5 == 0:
            pct = 25 + int(((idx + 1) / len(page_items)) * 60)
            _emit(progress, pct, f"Organized page {idx + 1} of {len(page_items)}...")

    src.close()
    out_name = "organized.pdf"
    out_path = output_dir / out_name
    out_doc.save(str(out_path), garbage=3, deflate=True)
    out_doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {
            "original_pages": total_pages,
            "output_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }


def scan_to_pdf(
    input_paths: List[Path],
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Convert scanned images into a clean, auto-oriented, optionally enhanced PDF."""
    if not input_paths:
        raise ProcessingError("Please upload at least one scanned image.")

    auto_enhance = bool(options.get("auto_enhance", True))
    apply_ocr = bool(options.get("apply_ocr", False))
    language = str(options.get("language", "eng"))
    warnings: List[str] = []

    processed_images: List[bytes] = []
    for idx, p in enumerate(input_paths):
        _emit(progress, 10 + int((idx / len(input_paths)) * 55), f"Processing scan {idx + 1} of {len(input_paths)}...")
        with Image.open(p) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            if auto_enhance:
                img = ImageOps.autocontrast(img, cutoff=1)
            # Crop uniform border padding if requested
            if options.get("auto_crop", False):
                gray = img.convert("L")
                mask = gray.point(lambda x: 0 if x > 240 else 255)
                bbox = mask.getbbox()
                if bbox:
                    w, h = img.size
                    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
                    if bw > w * 0.25 and bh > h * 0.25:
                        img = img.crop(bbox)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=88, optimize=True)
            processed_images.append(buf.getvalue())

    import img2pdf

    out_name = "scanned_document.pdf"
    out_path = output_dir / out_name
    _emit(progress, 75, "Assembling scanned PDF...")
    pdf_bytes = img2pdf.convert(processed_images)
    out_path.write_bytes(pdf_bytes)

    if apply_ocr:
        from app.services.optimize_service import ocr_pdf
        try:
            ocr_result = ocr_pdf(out_path, output_dir, {"language": language}, progress=progress)
            ocr_result["metadata"]["scanned_images"] = len(input_paths)
            return ocr_result
        except ProcessingError as exc:
            warnings.append(f"OCR skipped: {exc.message}")

    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {
            "scanned_images": len(input_paths),
            "total_pages": pages,
            "output_size_bytes": size_bytes,
            "ocr_applied": False,
        },
    }

