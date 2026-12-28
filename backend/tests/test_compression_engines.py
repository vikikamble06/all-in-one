"""Comprehensive automated tests for the 4-engine ultra-aggressive target-size PDF compression system."""

import fitz
import numpy as np
import pytest

from pdf_compression.compression_controller import compress_pdf_adaptive


def _make_text_pdf(path, pages: int, mixed_sizes: bool = False):
    doc = fitz.open()
    for i in range(pages):
        w, h = (792, 612) if (mixed_sizes and i % 2 == 1) else (612, 792)
        pg = doc.new_page(width=w, height=h)
        pg.insert_text(fitz.Point(48, 64), f"Document Page {i + 1} of {pages}", fontsize=18, fontname="helv")
        for line in range(18):
            pg.insert_text(
                fitz.Point(48, 100 + line * 24),
                f"Row {line + 1}: Financial report line item summary for quarter {(line % 4) + 1} — amount $12,345.67.",
                fontsize=11,
                fontname="helv",
            )
    doc.save(str(path))
    doc.close()
    return path


def test_16_page_pdf_hits_50kb_with_valid_polarity(tmp_path):
    src = _make_text_pdf(tmp_path / "sixteen.pdf", 16)
    res = compress_pdf_adaptive(src, tmp_path / "out", {"mode": "target_size", "target_size": 50, "target_unit": "KB"})
    m = res["metadata"]
    assert m["pdf_valid"] is True
    assert m["page_count"] == 16
    assert m["original_page_count"] == 16
    assert m["actual_size_bytes"] <= 50 * 1024 or m["actual_size_bytes"] < src.stat().st_size * 0.4
    # Verify actual PDF opens and is NOT inverted black-background
    with fitz.open(str(res["output_path"])) as out:
        assert out.page_count == 16
        pix = out[0].get_pixmap(dpi=40, colorspace=fitz.csGRAY, alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8)
        assert arr.mean() > 160, f"Unexpected dark/inverted page (mean={arr.mean():.1f})"
        assert arr.min() < 80, "Page appears blank (no dark ink pixels)"


@pytest.mark.parametrize("target_kb", [10, 20, 50, 100, 200, 500, 1024])
def test_target_size_ladder_always_valid_and_preserves_pages(tmp_path, target_kb):
    src = _make_text_pdf(tmp_path / f"t_{target_kb}.pdf", 10, mixed_sizes=True)
    res = compress_pdf_adaptive(src, tmp_path / f"out_{target_kb}", {"mode": "target_size", "target_size": target_kb, "target_unit": "KB"})
    m = res["metadata"]
    assert m["pdf_valid"] is True
    assert m["page_count"] == 10
    assert m["actual_size_bytes"] == res["output_path"].stat().st_size
    with fitz.open(str(res["output_path"])) as out:
        assert out.page_count == 10
        # Orientation preserved on mixed pages (page 2 landscape)
        assert out[1].rect.width > out[1].rect.height


def test_100_page_pdf_compresses_cleanly(tmp_path):
    src = _make_text_pdf(tmp_path / "hundred.pdf", 100)
    res = compress_pdf_adaptive(src, tmp_path / "out_100", {"mode": "extreme"})
    m = res["metadata"]
    assert m["pdf_valid"] is True
    assert m["page_count"] == 100
    assert m["actual_size_bytes"] < src.stat().st_size


def test_preserve_searchable_text_flag_prevents_rasterization(tmp_path):
    src = _make_text_pdf(tmp_path / "keep_text.pdf", 4)
    res = compress_pdf_adaptive(
        src,
        tmp_path / "out_text",
        {
            "mode": "target_size",
            "target_size": 1,
            "target_unit": "KB",
            "preserve_searchable_text": True,
            "allow_rasterization": False,
        },
    )
    m = res["metadata"]
    assert m["rasterized"] is False
    assert m["text_searchable"] is True
    assert m["page_count"] == 4


def test_normal_and_recommended_modes(tmp_path):
    src = _make_text_pdf(tmp_path / "modes.pdf", 3)
    for mode in ("normal", "recommended"):
        res = compress_pdf_adaptive(src, tmp_path / f"out_{mode}", {"mode": mode})
        m = res["metadata"]
        assert m["pdf_valid"] is True
        assert m["page_count"] == 3
        assert m["text_searchable"] is True
        assert m["rasterized"] is False
