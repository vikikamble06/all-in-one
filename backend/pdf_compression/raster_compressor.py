"""Engine 3: Extreme page rasterization with grayscale JPEG and native 1-bit CCITT Group 4 (/CCITTFaxDecode) PDF encoding."""

import io
from pathlib import Path
from typing import Any, Dict, Optional

import fitz
from PIL import Image, ImageFilter, ImageOps

from pdf_compression.normal_compressor import optimize_with_pikepdf
from pdf_compression.pdf_validator import validate_pdf


def _encode_ccitt_g4_stream(pil_1bit: Image.Image) -> Optional[bytes]:
    """Encode a 1-bit Pillow image using TIFF CCITT Group 4 and extract the raw strip bytes for PDF /CCITTFaxDecode."""
    try:
        import pikepdf  # noqa: F401
        buf = io.BytesIO()
        pil_1bit.save(buf, format="TIFF", compression="group4")
        tiff_bytes = buf.getvalue()
        if not tiff_bytes:
            return None
        # Parse raw TIFF strip bytes directly from TIFF header (Pillow writes a single uncompressed/group4 strip)
        buf.seek(0)
        with Image.open(buf) as tif:
            tags = tif.tag_v2
            offsets = tags.get(273)  # StripOffsets
            counts = tags.get(279)   # StripByteCounts
            if not offsets or not counts:
                return None
            # Combine strip payloads in order
            raw_parts = []
            for off, cnt in zip(offsets, counts):
                raw_parts.append(tiff_bytes[off : off + cnt])
            return b"".join(raw_parts)
    except Exception:
        return None


def _build_monochrome_pdf_ccitt(
    src_path: Path,
    output_path: Path,
    dpi: int,
    threshold: int = 190,
    dither: bool = False,
    sharpen: bool = False,
) -> bool:
    """Render every page to 1-bit monochrome and embed directly via native CCITT Group 4 (/CCITTFaxDecode K=-1)."""
    import pikepdf

    src_doc = fitz.open(str(src_path))
    pdf = pikepdf.Pdf.new()
    try:
        for page_idx in range(src_doc.page_count):
            page = src_doc[page_idx]
            rect = page.rect
            pw, ph = float(rect.width), float(rect.height)

            pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False)
            gray = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            if sharpen:
                gray = gray.filter(ImageFilter.SHARPEN)
            gray = ImageOps.autocontrast(gray, cutoff=0.5)

            if dither:
                mono = gray.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
            else:
                lut = [0 if i < threshold else 255 for i in range(256)]
                mono = gray.point(lut, mode="1")

            ccitt_bytes = _encode_ccitt_g4_stream(mono)
            if ccitt_bytes is None:
                return False

            w, h = mono.size
            # Build native PDF Image XObject using /CCITTFaxDecode K=-1 (Group 4)
            # In TIFF Group4, Pillow uses photometric WhiteIsZero/BlackIsZero; BlackIs1=False matches standard PDF rendering
            img_stream = pikepdf.Stream(
                pdf,
                ccitt_bytes,
                Type=pikepdf.Name("/XObject"),
                Subtype=pikepdf.Name("/Image"),
                Width=w,
                Height=h,
                BitsPerComponent=1,
                ColorSpace=pikepdf.Name("/DeviceGray"),
                Filter=pikepdf.Name("/CCITTFaxDecode"),
                DecodeParms=pikepdf.Dictionary(
                    K=-1,
                    Columns=w,
                    Rows=h,
                    BlackIs1=True,
                ),
            )
            # Add page matching original dimensions & orientation
            res = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=img_stream))
            content = f"q {pw:.2f} 0 0 {ph:.2f} 0 0 cm /Im0 Do Q".encode("ascii")
            new_page = pikepdf.Dictionary(
                Type=pikepdf.Name("/Page"),
                MediaBox=[0, 0, pw, ph],
                Resources=res,
                Contents=pikepdf.Stream(pdf, content),
            )
            pdf.pages.append(pikepdf.Page(new_page))

        pdf.save(
            str(output_path),
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception:
        return False
    finally:
        src_doc.close()
        pdf.close()


def _build_jpeg_raster_pdf(
    src_path: Path,
    output_path: Path,
    dpi: int,
    jpeg_quality: int,
    grayscale: bool = True,
    max_dim: int = 0,
    subsampling: int = 2,
) -> bool:
    """Render every page to compressed JPEG (color or grayscale) and pack minimally via pikepdf."""
    import pikepdf

    src_doc = fitz.open(str(src_path))
    pdf = pikepdf.Pdf.new()
    try:
        cs = fitz.csGRAY if grayscale else fitz.csRGB
        for page_idx in range(src_doc.page_count):
            page = src_doc[page_idx]
            rect = page.rect
            pw, ph = float(rect.width), float(rect.height)

            pix = page.get_pixmap(dpi=dpi, colorspace=cs, alpha=False)
            mode = "L" if grayscale else "RGB"
            img = Image.frombytes(mode, (pix.width, pix.height), pix.samples)

            if max_dim > 0 and max(img.size) > max_dim:
                ratio = max_dim / float(max(img.size))
                new_sz = (max(1, int(img.size[0] * ratio)), max(1, int(img.size[1] * ratio)))
                img = img.resize(new_sz, Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            save_kw: Dict[str, Any] = {"format": "JPEG", "quality": max(1, min(95, jpeg_quality)), "optimize": True}
            if not grayscale:
                save_kw["subsampling"] = subsampling
            img.save(buf, **save_kw)
            jpg_bytes = buf.getvalue()
            w, h = img.size

            img_stream = pikepdf.Stream(
                pdf,
                jpg_bytes,
                Type=pikepdf.Name("/XObject"),
                Subtype=pikepdf.Name("/Image"),
                Width=w,
                Height=h,
                BitsPerComponent=8,
                ColorSpace=pikepdf.Name("/DeviceGray" if grayscale else "/DeviceRGB"),
                Filter=pikepdf.Name("/DCTDecode"),
            )
            res = pikepdf.Dictionary(XObject=pikepdf.Dictionary(I=img_stream))
            content = f"q {pw:.1f} 0 0 {ph:.1f} 0 0 cm /I Do Q".encode("ascii")
            new_page = pikepdf.Dictionary(
                Type=pikepdf.Name("/Page"),
                MediaBox=[0, 0, pw, ph],
                Resources=res,
                Contents=pikepdf.Stream(pdf, content),
            )
            pdf.pages.append(pikepdf.Page(new_page))

        pdf.save(
            str(output_path),
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception:
        return False
    finally:
        src_doc.close()
        pdf.close()


def run_raster_compressor(
    input_path: Path,
    output_path: Path,
    expected_pages: int,
    dpi: int = 72,
    jpeg_quality: int = 35,
    mode: str = "grayscale",  # color | grayscale | monochrome
    threshold: int = 190,
    dither: bool = False,
    max_dim: int = 0,
) -> Dict[str, Any]:
    """Rasterize every page to grayscale/color JPEG or 1-bit CCITT Group 4 monochrome."""
    if mode == "monochrome":
        ok = _build_monochrome_pdf_ccitt(input_path, output_path, dpi=dpi, threshold=threshold, dither=dither)
        engine_label = f"raster_ccitt_g4_{dpi}dpi"
    elif mode == "color":
        ok = _build_jpeg_raster_pdf(input_path, output_path, dpi=dpi, jpeg_quality=jpeg_quality, grayscale=False, max_dim=max_dim)
        engine_label = f"raster_color_jpeg_{dpi}dpi_q{jpeg_quality}"
    else:
        ok = _build_jpeg_raster_pdf(input_path, output_path, dpi=dpi, jpeg_quality=jpeg_quality, grayscale=True, max_dim=max_dim)
        engine_label = f"raster_gray_jpeg_{dpi}dpi_q{jpeg_quality}"

    if not ok:
        return {"success": False, "error": f"Rasterization ({engine_label}) failed."}

    val = validate_pdf(output_path, expected_pages=expected_pages)
    if not val["valid"]:
        return {"success": False, "error": val["error"]}

    return {
        "success": True,
        "engine": engine_label,
        "output_path": output_path,
        "size_bytes": val["size_bytes"],
        "validation": val,
        "text_preserved": False,
        "rasterized": True,
        "details": {
            "dpi": dpi,
            "jpeg_quality": jpeg_quality if mode != "monochrome" else None,
            "color_mode": mode,
            "threshold": threshold if mode == "monochrome" else None,
            "dither": dither if mode == "monochrome" else None,
        },
    }
