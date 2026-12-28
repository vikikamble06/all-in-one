"""PDF Security service: protect, unlock (authorized only), sign, permanent redact, compare."""

import base64
import difflib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
from PIL import Image, ImageChops, ImageDraw

from app.services.utils import (
    ProcessingError,
    open_pdf_checked,
    parse_page_ranges,
    verify_pdf_output,
)

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(cb: ProgressFn, pct: int, msg: str) -> None:
    if cb:
        cb(pct, msg)


def protect_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    user_password = str(options.get("user_password", "")).strip()
    owner_password = str(options.get("owner_password", "")).strip() or user_password

    if not user_password or len(user_password) < 4:
        raise ProcessingError("Password must be at least 4 characters long.")

    allow_print = bool(options.get("allow_print", True))
    allow_copy = bool(options.get("allow_copy", False))
    allow_modify = bool(options.get("allow_modify", False))
    allow_annotate = bool(options.get("allow_annotate", False))

    perms = 0
    if allow_print:
        perms |= fitz.PDF_PERM_PRINT
    if allow_copy:
        perms |= fitz.PDF_PERM_COPY
    if allow_modify:
        perms |= fitz.PDF_PERM_MODIFY
    if allow_annotate:
        perms |= fitz.PDF_PERM_ANNOTATE

    _emit(progress, 35, "Encrypting PDF with AES-256...")
    doc = open_pdf_checked(input_path, password=options.get("current_password"))
    out_name = "protected.pdf"
    out_path = output_dir / out_name
    doc.save(
        str(out_path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw=user_password,
        owner_pw=owner_password,
        permissions=perms,
        garbage=3,
        deflate=True,
    )
    doc.close()

    # Verify encrypted PDF actually rejects open without password
    with fitz.open(str(out_path)) as verify_doc:
        if not verify_doc.is_encrypted:
            raise ProcessingError("Failed to apply encryption to PDF.", status_code=500)
        if not verify_doc.authenticate(user_password):
            raise ProcessingError("Encryption verification failed.", status_code=500)
        page_count = verify_doc.page_count

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": ["Store your password securely. We do not save PDF passwords on our servers."],
        "metadata": {
            "encryption": "AES-256",
            "page_count": page_count,
            "allow_print": allow_print,
            "allow_copy": allow_copy,
            "allow_modify": allow_modify,
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def unlock_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Remove password protection ONLY when the user supplies the correct password."""
    password = str(options.get("password", ""))
    _emit(progress, 30, "Verifying PDF encryption status and provided password...")

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise ProcessingError(f"Could not open PDF file: {exc}")

    was_encrypted = doc.is_encrypted
    if was_encrypted:
        if not password:
            doc.close()
            raise ProcessingError(
                "This PDF is password-protected. Authorized unlock requires entering the correct password.",
                status_code=422,
            )
        if not doc.authenticate(password):
            doc.close()
            raise ProcessingError(
                "Incorrect password. For security and legal compliance, unknown passwords cannot be bypassed.",
                status_code=403,
            )

    out_name = "unlocked.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), encryption=fitz.PDF_ENCRYPT_NONE, garbage=3, deflate=True)
    doc.close()

    pages, size_bytes = verify_pdf_output(out_path)
    warnings = []
    if not was_encrypted:
        warnings.append("This PDF was not password-protected. Returning a clean copy.")
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {"was_encrypted": was_encrypted, "page_count": pages, "output_size_bytes": size_bytes},
    }


def sign_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    signature_image_path: Optional[Path] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Apply a visual signature (drawn/uploaded/typed) with signer metadata, clearly distinguishing from PKI digital signature."""
    signer_name = str(options.get("signer_name", "")).strip()
    date_str = str(options.get("date", "")).strip() or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    page_num = int(options.get("page", 1))
    x = float(options.get("x", 360))
    y = float(options.get("y", 680))
    width = max(60.0, min(350.0, float(options.get("width", 180))))
    height = max(30.0, min(150.0, float(options.get("height", 65))))
    signature_data_url = options.get("signature_data_url")

    doc = open_pdf_checked(input_path, password=options.get("password"))
    if page_num < 1 or page_num > doc.page_count:
        page_num = doc.page_count
    page = doc[page_num - 1]
    rect = page.rect
    # Clamp coordinates inside page
    x = max(10.0, min(x, max(10.0, rect.width - width - 10)))
    y = max(10.0, min(y, max(10.0, rect.height - height - 30)))

    _emit(progress, 40, f"Placing signature on page {page_num}...")
    sig_bytes: Optional[bytes] = None
    if signature_image_path and signature_image_path.exists():
        sig_bytes = signature_image_path.read_bytes()
    elif signature_data_url:
        try:
            raw_b64 = str(signature_data_url).split(",", 1)[-1]
            sig_bytes = base64.b64decode(raw_b64)
        except Exception:
            raise ProcessingError("Invalid drawn signature data.")

    if sig_bytes:
        with Image.open(io.BytesIO(sig_bytes)) as im:
            buf = io.BytesIO()
            im.convert("RGBA").save(buf, format="PNG")
            page.insert_image(fitz.Rect(x, y, x + width, y + height), stream=buf.getvalue(), overlay=True)
    elif signer_name:
        # Styled typed visual signature
        page.insert_text(fitz.Point(x + 6, y + height * 0.65), signer_name, fontname="tiit", fontsize=24, color=(0.08, 0.16, 0.42))
    else:
        doc.close()
        raise ProcessingError("Please draw a signature, upload a signature image, or enter a signer name.")

    # Subtle signature line and metadata caption
    page.draw_line(fitz.Point(x, y + height + 2), fitz.Point(x + width, y + height + 2), color=(0.4, 0.45, 0.55), width=0.8)
    caption = f"Signed by: {signer_name or 'Signer'}  |  Date: {date_str}"
    page.insert_text(fitz.Point(x, y + height + 13), caption, fontname="helv", fontsize=8, color=(0.3, 0.35, 0.45))

    out_name = "signed.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=3, deflate=True)
    doc.close()
    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [
            "This is a VISUAL signature, not a legally verifiable X.509 cryptographic digital signature. "
            "Configure SIGNING_CERT_PATH and SIGNING_KEY_PATH for certificate-backed PKI signing."
        ],
        "metadata": {
            "signature_type": "visual",
            "signer_name": signer_name,
            "date": date_str,
            "signed_page": page_num,
            "total_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }


def redact_pdf(
    input_path: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Permanently remove sensitive text terms and/or selected rectangular regions and verify underlying text is gone."""
    terms_raw = options.get("terms", [])
    if isinstance(terms_raw, str):
        terms = [t.strip() for t in terms_raw.replace("\n", ",").split(",") if t.strip()]
    else:
        terms = [str(t).strip() for t in terms_raw if str(t).strip()]
    regions: List[Dict[str, Any]] = options.get("regions", []) or []

    if not terms and not regions:
        raise ProcessingError("Please provide at least one sensitive text term or rectangular region to redact.")

    doc = open_pdf_checked(input_path, password=options.get("password"))
    redacted_count = 0
    _emit(progress, 30, "Marking sensitive content for permanent redaction...")

    for p_idx, page in enumerate(doc):
        page_marked = False
        for term in terms:
            rects = page.search_for(term)
            for rect in rects:
                page.add_redact_annot(rect, fill=(0, 0, 0))
                redacted_count += 1
                page_marked = True
        for reg in regions:
            if int(reg.get("page", 1)) == p_idx + 1:
                r = fitz.Rect(
                    float(reg["x"]),
                    float(reg["y"]),
                    float(reg["x"]) + float(reg["width"]),
                    float(reg["y"]) + float(reg["height"]),
                )
                page.add_redact_annot(r, fill=(0, 0, 0))
                redacted_count += 1
                page_marked = True
        if page_marked:
            # Permanently scrub text, vectors, and intersecting image pixels underneath
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)

    # Strip hidden metadata that might leak sensitive strings
    doc.set_metadata({})
    try:
        doc.del_xml_metadata()
    except Exception:
        pass

    out_name = "redacted.pdf"
    out_path = output_dir / out_name
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    doc.close()

    # Verify redaction: ensure none of the redacted terms remain extractable
    leaked_terms = []
    with fitz.open(str(out_path)) as vdoc:
        full_text = "\n".join(p.get_text("text") for p in vdoc).lower()
        for term in terms:
            if term.lower() in full_text:
                leaked_terms.append(term)
        pages = vdoc.page_count

    warnings = []
    if leaked_terms:
        warnings.append(f"Verification alert: term(s) still detected in text layer: {', '.join(leaked_terms)}")
    if redacted_count == 0:
        warnings.append("No matching sensitive text or regions were found to redact.")

    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": warnings,
        "metadata": {
            "redactions_applied": redacted_count,
            "verified_clean": len(leaked_terms) == 0,
            "page_count": pages,
            "output_size_bytes": out_path.stat().st_size,
        },
    }


def compare_pdfs(
    path_a: Path,
    path_b: Path,
    output_dir: Path,
    options: Dict[str, Any],
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    """Compare two PDFs: text differences, added/removed pages, and visual diff highlighting report PDF."""
    doc_a = open_pdf_checked(path_a, password=options.get("password_a"))
    doc_b = open_pdf_checked(path_b, password=options.get("password_b"))

    pages_a = doc_a.page_count
    pages_b = doc_b.page_count
    max_pages = max(pages_a, pages_b)
    _emit(progress, 20, f"Comparing {pages_a} page(s) vs {pages_b} page(s)...")

    report_pdf = fitz.open()
    summary_lines = [
        "DocuNova - Document Comparison Report",
        f"Document A pages: {pages_a}  |  Document B pages: {pages_b}",
        f"Page count delta: {pages_b - pages_a:+d}",
        "",
    ]
    text_diff_items: List[Dict[str, Any]] = []
    visual_diff_pages = 0

    for idx in range(max_pages):
        pct = 20 + int(((idx + 1) / max_pages) * 65)
        _emit(progress, pct, f"Comparing page {idx + 1} of {max_pages}...")

        if idx >= pages_a:
            summary_lines.append(f"Page {idx + 1}: ADDED in Document B")
            text_diff_items.append({"page": idx + 1, "status": "added", "diff_lines": 1})
            report_pdf.insert_pdf(doc_b, from_page=idx, to_page=idx)
            continue
        if idx >= pages_b:
            summary_lines.append(f"Page {idx + 1}: REMOVED from Document A")
            text_diff_items.append({"page": idx + 1, "status": "removed", "diff_lines": 1})
            report_pdf.insert_pdf(doc_a, from_page=idx, to_page=idx)
            continue

        txt_a = doc_a[idx].get_text("text").splitlines()
        txt_b = doc_b[idx].get_text("text").splitlines()
        diff = list(difflib.unified_diff(txt_a, txt_b, lineterm="", n=1))
        changed_lines = [d for d in diff if (d.startswith("+") or d.startswith("-")) and not d.startswith(("+++", "---"))]

        # Visual pixel diff
        pix_a = doc_a[idx].get_pixmap(dpi=96, alpha=False)
        pix_b = doc_b[idx].get_pixmap(dpi=96, alpha=False)
        im_a = Image.frombytes("RGB", [pix_a.width, pix_a.height], pix_a.samples)
        im_b = Image.frombytes("RGB", [pix_b.width, pix_b.height], pix_b.samples)
        if im_a.size != im_b.size:
            im_b = im_b.resize(im_a.size)
        ch_diff = ImageChops.difference(im_a, im_b)
        bbox = ch_diff.getbbox()
        has_visual_diff = bbox is not None

        if has_visual_diff:
            visual_diff_pages += 1
            # Create side-by-side comparison page with red highlight overlay on changed pixels
            highlight = im_b.copy()
            mask = ch_diff.convert("L").point(lambda p: 160 if p > 20 else 0)
            red_layer = Image.new("RGB", im_b.size, (239, 68, 68))
            highlight = Image.composite(red_layer, highlight, mask)

            canvas = Image.new("RGB", (im_a.width * 2 + 20, im_a.height + 40), (248, 250, 252))
            canvas.paste(im_a, (0, 36))
            canvas.paste(highlight, (im_a.width + 20, 36))
            draw = ImageDraw.Draw(canvas)
            draw.text((10, 10), f"Page {idx + 1} - Original (A)", fill=(30, 41, 59))
            draw.text((im_a.width + 30, 10), f"Page {idx + 1} - Modified (B, diffs highlighted in red)", fill=(185, 28, 28))
            buf = io.BytesIO()
            canvas.save(buf, format="JPEG", quality=85)
            rp = report_pdf.new_page(width=canvas.width, height=canvas.height)
            rp.insert_image(fitz.Rect(0, 0, canvas.width, canvas.height), stream=buf.getvalue())

        status_str = "modified" if (changed_lines or has_visual_diff) else "identical"
        summary_lines.append(f"Page {idx + 1}: {status_str.upper()} ({len(changed_lines)} text diff line(s))")
        text_diff_items.append({
            "page": idx + 1,
            "status": status_str,
            "diff_lines": len(changed_lines),
            "sample_diff": diff[:20],
        })

    doc_a.close()
    doc_b.close()

    # Prepend summary cover page
    cover = report_pdf.new_page(pno=0, width=612, height=792)
    cover.insert_textbox(fitz.Rect(42, 42, 570, 750), "\n".join(summary_lines[:60]), fontsize=11, fontname="helv", color=(0.12, 0.16, 0.24))

    out_name = "comparison_report.pdf"
    out_path = output_dir / out_name
    report_pdf.save(str(out_path), garbage=3, deflate=True)
    report_pdf.close()

    pages, size_bytes = verify_pdf_output(out_path)
    return {
        "output_path": out_path,
        "output_filename": out_name,
        "output_mime_type": "application/pdf",
        "warnings": [],
        "metadata": {
            "pages_a": pages_a,
            "pages_b": pages_b,
            "visual_diff_pages": visual_diff_pages,
            "text_diffs": text_diff_items[:50],
            "report_pages": pages,
            "output_size_bytes": size_bytes,
        },
    }

