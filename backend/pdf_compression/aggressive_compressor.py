"""Engine 2: Aggressive embedded image compression + font subsetting + tag-tree stripping (keeps searchable text)."""

import io
from pathlib import Path
from typing import Any, Dict

import fitz
from PIL import Image

from pdf_compression.normal_compressor import optimize_with_pikepdf
from pdf_compression.pdf_validator import validate_pdf


def run_aggressive_compressor(
    input_path: Path,
    output_path: Path,
    expected_pages: int,
    jpeg_quality: int = 40,
    max_image_dim: int = 1000,
    grayscale_images: bool = True,
    strip_metadata: bool = True,
    subset_fonts: bool = True,
    strip_structure_tree: bool = True,
) -> Dict[str, Any]:
    """Aggressively downsample/recompress embedded images and remove unnecessary PDF tag/metadata bloat."""
    doc = fitz.open(str(input_path))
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
                    if orig_w < 24 or orig_h < 24:
                        continue
                    # Preserve soft masks safely
                    if img_info[1] != 0:
                        continue

                    with Image.open(io.BytesIO(orig_bytes)) as pil_img:
                        work = pil_img.convert("L" if grayscale_images else "RGB")
                        if max_image_dim > 0 and max(work.size) > max_image_dim:
                            ratio = max_image_dim / float(max(work.size))
                            new_sz = (max(1, int(work.size[0] * ratio)), max(1, int(work.size[1] * ratio)))
                            work = work.resize(new_sz, Image.Resampling.LANCZOS)

                        buf = io.BytesIO()
                        work.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
                        new_bytes = buf.getvalue()
                        if len(new_bytes) < len(orig_bytes):
                            page.replace_image(xref, stream=new_bytes)
                            images_optimized += 1
                except Exception:
                    continue

        if subset_fonts:
            try:
                doc.subset_fonts()
            except Exception:
                pass

        if strip_structure_tree:
            try:
                root = doc.pdf_catalog()
                for key in ("StructTreeRoot", "MarkInfo", "PieceInfo", "Lang", "Metadata", "OutputIntents", "OCProperties"):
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

    # Optional pikepdf pass
    pike_tmp = output_path.with_suffix(".agg_pk.pdf")
    if optimize_with_pikepdf(output_path, pike_tmp):
        pv = validate_pdf(pike_tmp, expected_pages=expected_pages)
        if pv["valid"] and pv["size_bytes"] < output_path.stat().st_size:
            pike_tmp.replace(output_path)
        else:
            pike_tmp.unlink(missing_ok=True)
    else:
        pike_tmp.unlink(missing_ok=True)

    val = validate_pdf(output_path, expected_pages=expected_pages, check_text_layer=True)
    if not val["valid"]:
        return {"success": False, "error": val["error"]}

    return {
        "success": True,
        "engine": "aggressive_image_and_fonts",
        "output_path": output_path,
        "size_bytes": val["size_bytes"],
        "validation": val,
        "text_preserved": val["text_searchable"],
        "rasterized": False,
        "details": {
            "jpeg_quality": jpeg_quality,
            "max_image_dim": max_image_dim,
            "grayscale_images": grayscale_images,
            "images_optimized": images_optimized,
            "strip_structure_tree": strip_structure_tree,
        },
    }
