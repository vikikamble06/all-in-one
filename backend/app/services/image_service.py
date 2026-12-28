"""Advanced image utilities: compress, convert, resize, crop, rotate, DPI, extract images from PDF."""

import io
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
from PIL import Image, ImageOps

from app.services.utils import ProcessingError, open_pdf_checked

ProgressFn = Optional[Callable[[int, str], None]]

FORMAT_MAP = {
    "jpg": ("JPEG", ".jpg", "image/jpeg"),
    "jpeg": ("JPEG", ".jpg", "image/jpeg"),
    "png": ("PNG", ".png", "image/png"),
    "webp": ("WEBP", ".webp", "image/webp"),
    "bmp": ("BMP", ".bmp", "image/bmp"),
    "tiff": ("TIFF", ".tiff", "image/tiff"),
    "tif": ("TIFF", ".tiff", "image/tiff"),
    "gif": ("GIF", ".gif", "image/gif"),
}


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def _prepare_mode_for_format(img: Image.Image, pil_fmt: str) -> Image.Image:
    """Preserve transparency when output format supports alpha; flatten onto white otherwise."""
    if pil_fmt in ("JPEG", "BMP"):
        if img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            return bg
        if img.mode != "RGB":
            return img.convert("RGB")
        return img
    if pil_fmt in ("PNG", "WEBP", "TIFF"):
        return img
    return img.convert("RGB") if img.mode not in ("RGB", "RGBA", "P", "L") else img


def _save_image_bytes(img: Image.Image, pil_fmt: str, quality: int, dpi: Optional[int] = None) -> bytes:
    work = _prepare_mode_for_format(img, pil_fmt)
    buf = io.BytesIO()
    save_kwargs: Dict[str, Any] = {}
    if dpi and dpi > 0:
        save_kwargs["dpi"] = (dpi, dpi)
    if pil_fmt in ("JPEG", "WEBP"):
        save_kwargs["quality"] = max(10, min(100, quality))
        save_kwargs["optimize"] = True
    elif pil_fmt == "PNG":
        save_kwargs["optimize"] = True
        save_kwargs["compress_level"] = 9 if quality < 70 else 6
    work.save(buf, format=pil_fmt, **save_kwargs)
    return buf.getvalue()


def compress_image(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    quality = max(10, min(95, int(options.get("quality", 75))))
    target_kb = options.get("target_size_kb")
    orig_size = input_path.stat().st_size
    ext_in = input_path.suffix.lower().lstrip(".")
    out_fmt = str(options.get("format", ext_in if ext_in in FORMAT_MAP else "jpg")).lower()
    pil_fmt, out_ext, mime = FORMAT_MAP.get(out_fmt, FORMAT_MAP["jpg"])

    _emit(progress, 30, "Optimizing image...")
    with Image.open(input_path) as raw:
        img = ImageOps.exif_transpose(raw)
        orig_w, orig_h = img.size
        warnings: List[str] = []

        if target_kb is not None and str(target_kb).strip() != "":
            target_bytes = int(float(target_kb) * 1024)
            if target_bytes <= 0:
                raise ProcessingError("Target size must be greater than 0.")
            best_bytes = _save_image_bytes(img, pil_fmt, quality)
            chosen_q = quality
            # Iterative quality reduction
            if len(best_bytes) > target_bytes and pil_fmt in ("JPEG", "WEBP"):
                for q in range(quality, 9, -8):
                    candidate = _save_image_bytes(img, pil_fmt, q)
                    best_bytes, chosen_q = candidate, q
                    if len(best_bytes) <= target_bytes:
                        break
            # Gentle downscale fallback if still over target
            work = img.copy()
            scale_step = 0.85
            while len(best_bytes) > target_bytes and max(work.size) > 200:
                new_sz = (max(1, int(work.size[0] * scale_step)), max(1, int(work.size[1] * scale_step)))
                work = work.resize(new_sz, Image.Resampling.LANCZOS)
                candidate = _save_image_bytes(work, pil_fmt, max(15, chosen_q))
                best_bytes = candidate
            if len(best_bytes) > target_bytes:
                warnings.append(f"Could not compress below {target_kb} KB without excessive degradation. Returning smallest achievable image.")
        else:
            best_bytes = _save_image_bytes(img, pil_fmt, quality)
            chosen_q = quality

    out_name = f"compressed{out_ext}"
    out_path = output_dir / out_name
    out_path.write_bytes(best_bytes)
    new_size = out_path.stat().st_size
    reduction = round(((orig_size - new_size) / orig_size) * 100, 1) if orig_size > 0 else 0.0

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": mime,
        "warnings": warnings,
        "metadata": {
            "original_size_bytes": orig_size,
            "compressed_size_bytes": new_size,
            "reduction_percent": reduction,
            "dimensions": f"{orig_w}x{orig_h}",
            "quality_used": chosen_q,
            "format": pil_fmt,
        },
    }


def convert_image(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    target_fmt = str(options.get("target_format", "png")).lower()
    if target_fmt not in FORMAT_MAP:
        raise ProcessingError(f"Unsupported output format '{target_fmt}'. Supported: jpg, png, webp, bmp, tiff, gif.")
    pil_fmt, out_ext, mime = FORMAT_MAP[target_fmt]
    quality = max(15, min(100, int(options.get("quality", 90))))
    dpi = int(options.get("dpi")) if options.get("dpi") else None
    rotate_angle = int(options.get("rotate", 0))

    _emit(progress, 40, f"Converting image to {pil_fmt}...")
    with Image.open(input_path) as raw:
        img = ImageOps.exif_transpose(raw)
        if rotate_angle:
            img = img.rotate(-rotate_angle, expand=True)
        out_bytes = _save_image_bytes(img, pil_fmt, quality, dpi=dpi)
        w, h = img.size

    out_name = f"converted{out_ext}"
    out_path = output_dir / out_name
    out_path.write_bytes(out_bytes)
    warnings = []
    if pil_fmt in ("JPEG", "BMP"):
        warnings.append(f"{pil_fmt} does not support transparency; transparent areas were filled with white.")
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": mime,
        "warnings": warnings,
        "metadata": {
            "format": pil_fmt,
            "dimensions": f"{w}x{h}",
            "dpi": dpi,
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def resize_image(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    req_w = options.get("width")
    req_h = options.get("height")
    maintain_aspect = bool(options.get("maintain_aspect", True))
    scale_percent = options.get("scale_percent")
    dpi = int(options.get("dpi")) if options.get("dpi") else None
    quality = max(15, min(100, int(options.get("quality", 90))))
    ext_in = input_path.suffix.lower().lstrip(".")
    out_fmt = str(options.get("format", ext_in if ext_in in FORMAT_MAP else "png")).lower()
    pil_fmt, out_ext, mime = FORMAT_MAP.get(out_fmt, FORMAT_MAP["png"])

    _emit(progress, 40, "Resizing image...")
    with Image.open(input_path) as raw:
        img = ImageOps.exif_transpose(raw)
        orig_w, orig_h = img.size

        if scale_percent:
            factor = max(0.05, min(4.0, float(scale_percent) / 100.0))
            new_w, new_h = max(1, int(orig_w * factor)), max(1, int(orig_h * factor))
        else:
            w = int(req_w) if req_w else None
            h = int(req_h) if req_h else None
            if not w and not h:
                raise ProcessingError("Please specify target width, height, or scale percentage.")
            if maintain_aspect:
                if w and h:
                    ratio = min(w / orig_w, h / orig_h)
                    new_w, new_h = max(1, int(orig_w * ratio)), max(1, int(orig_h * ratio))
                elif w:
                    new_w = max(1, w)
                    new_h = max(1, int(orig_h * (w / orig_w)))
                else:
                    new_h = max(1, h)
                    new_w = max(1, int(orig_w * (h / orig_h)))
            else:
                new_w = max(1, w or orig_w)
                new_h = max(1, h or orig_h)

        if new_w > 12000 or new_h > 12000:
            raise ProcessingError("Requested dimensions exceed maximum allowed size (12000px).")

        resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        out_bytes = _save_image_bytes(resized, pil_fmt, quality, dpi=dpi)

    out_name = f"resized_{new_w}x{new_h}{out_ext}"
    out_path = output_dir / out_name
    out_path.write_bytes(out_bytes)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": mime,
        "warnings": [],
        "metadata": {
            "original_dimensions": f"{orig_w}x{orig_h}",
            "new_dimensions": f"{new_w}x{new_h}",
            "dpi": dpi,
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def crop_image(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    x = int(options.get("x", 0))
    y = int(options.get("y", 0))
    width = int(options.get("width", 0))
    height = int(options.get("height", 0))
    rotate_angle = int(options.get("rotate", 0))
    quality = max(15, min(100, int(options.get("quality", 90))))
    ext_in = input_path.suffix.lower().lstrip(".")
    out_fmt = str(options.get("format", ext_in if ext_in in FORMAT_MAP else "png")).lower()
    pil_fmt, out_ext, mime = FORMAT_MAP.get(out_fmt, FORMAT_MAP["png"])

    _emit(progress, 40, "Cropping image...")
    with Image.open(input_path) as raw:
        img = ImageOps.exif_transpose(raw)
        if rotate_angle:
            img = img.rotate(-rotate_angle, expand=True)
        iw, ih = img.size
        if width <= 0 or height <= 0:
            # Allow percentage crop margins fallback
            x = max(0, x)
            y = max(0, y)
            width = iw - x
            height = ih - y
        left = max(0, min(iw - 1, x))
        top = max(0, min(ih - 1, y))
        right = max(left + 1, min(iw, left + width))
        bottom = max(top + 1, min(ih, top + height))
        cropped = img.crop((left, top, right, bottom))
        cw, ch = cropped.size
        out_bytes = _save_image_bytes(cropped, pil_fmt, quality)

    out_name = f"cropped_{cw}x{ch}{out_ext}"
    out_path = output_dir / out_name
    out_path.write_bytes(out_bytes)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": mime,
        "warnings": [],
        "metadata": {
            "original_dimensions": f"{iw}x{ih}",
            "cropped_dimensions": f"{cw}x{ch}",
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def extract_images_from_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    doc = open_pdf_checked(input_path, password=options.get("password"))
    seen_xrefs = set()
    extracted: List[tuple] = []

    _emit(progress, 25, "Scanning PDF pages for embedded images...")
    for p_idx, page in enumerate(doc):
        for img_idx, info in enumerate(page.get_images(full=True)):
            xref = info[0]
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)
            base = doc.extract_image(xref)
            if not base or not base.get("image"):
                continue
            ext = base.get("ext", "png").lower()
            fname = f"page_{p_idx + 1}_img_{img_idx + 1}.{ext}"
            extracted.append((fname, base["image"], ext))
    doc.close()

    if not extracted:
        raise ProcessingError("No embedded images were found in this PDF document.")

    if len(extracted) == 1:
        fname, data, ext = extracted[0]
        out_path = output_dir / fname
        out_path.write_bytes(data)
        _, _, mime = FORMAT_MAP.get(ext, ("PNG", f".{ext}", f"image/{ext}"))
        return {
            "output_path": out_path,
            "output_filename": fname,
            "output_mime_type": mime,
            "warnings": [],
            "metadata": {"extracted_count": 1, "output_size_bytes": len(data)},
        }

    zip_name = "extracted_images.zip"
    zip_path = output_dir / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, data, _ext in extracted:
            zf.writestr(fname, data)

    return {
        "output_path": zip_path,
        "output_filename": zip_name,
        "output_mime_type": "application/zip",
        "warnings": [],
        "metadata": {"extracted_count": len(extracted), "output_size_bytes": zip_path.stat().st_size},
    }

