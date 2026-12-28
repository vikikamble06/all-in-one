"""End-to-end tests for Organize PDF and Optimize PDF endpoints."""

import io
import json
import zipfile

import fitz

from tests.conftest import wait_for_job


def test_merge_pdfs(client, sample_files):
    with open(sample_files["multi"], "rb") as f1, open(sample_files["table"], "rb") as f2:
        resp = client.post(
            "/api/pdf/merge",
            files=[("files", ("multi.pdf", f1, "application/pdf")), ("files", ("table.pdf", f2, "application/pdf"))],
        )
    assert resp.status_code == 200
    job = wait_for_job(client, resp.json()["job_id"])
    assert job["status"] == "completed", job
    dl = client.get(job["download_url"])
    assert dl.status_code == 200
    with fitz.open(stream=dl.content, filetype="pdf") as out:
        assert out.page_count == 5


def test_split_pdf_all_and_ranges(client, sample_files):
    with open(sample_files["multi"], "rb") as f:
        resp = client.post(
            "/api/pdf/split",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"mode": "all"})},
        )
    assert resp.status_code == 200
    job = wait_for_job(client, resp.json()["job_id"])
    assert job["status"] == "completed", job
    dl = client.get(job["download_url"])
    with zipfile.ZipFile(io.BytesIO(dl.content)) as zf:
        assert len(zf.namelist()) == 4

    # Equal groups
    with open(sample_files["multi"], "rb") as f:
        resp = client.post(
            "/api/pdf/split",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"mode": "equal_groups", "group_size": 2})},
        )
    job = wait_for_job(client, resp.json()["job_id"])
    assert job["status"] == "completed", job
    with zipfile.ZipFile(io.BytesIO(client.get(job["download_url"]).content)) as zf:
        assert len(zf.namelist()) == 2


def test_remove_and_extract_pages(client, sample_files):
    with open(sample_files["multi"], "rb") as f:
        r = client.post(
            "/api/pdf/remove-pages",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"pages": "2, 4"})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 2

    with open(sample_files["multi"], "rb") as f:
        r = client.post(
            "/api/pdf/extract-pages",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"pages": "1, 3"})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 2


def test_organize_and_scan_to_pdf(client, sample_files):
    with open(sample_files["multi"], "rb") as f:
        r = client.post(
            "/api/pdf/organize",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"pages_order": [{"page": 3, "rotation": 90}, {"page": 1, "rotation": 0}, {"page": 1, "rotation": 180}]})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 3
        assert out[0].rotation == 90

    with open(sample_files["jpg"], "rb") as f1, open(sample_files["png"], "rb") as f2:
        r = client.post(
            "/api/pdf/scan-to-pdf",
            files=[("files", ("p1.jpg", f1, "image/jpeg")), ("files", ("p2.png", f2, "image/png"))],
            data={"options": json.dumps({"auto_crop": True, "auto_enhance": True})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 2


def test_compress_pdf_preset_and_target(client, sample_files):
    orig_size = sample_files["with_image"].stat().st_size
    with open(sample_files["with_image"], "rb") as f:
        r = client.post(
            "/api/pdf/compress",
            files={"file": ("with_image.pdf", f, "application/pdf")},
            data={"options": json.dumps({"level": "extreme"})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    out_bytes = client.get(job["download_url"]).content
    assert len(out_bytes) < orig_size
    with fitz.open(stream=out_bytes, filetype="pdf") as out:
        assert out.page_count == 1

    # Impossible tiny target -> returns valid smallest PDF with honest warning
    with open(sample_files["with_image"], "rb") as f:
        r = client.post(
            "/api/pdf/compress",
            files={"file": ("with_image.pdf", f, "application/pdf")},
            data={"options": json.dumps({"target_size_kb": 1})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    if not job["result_metadata"]["target_met"]:
        assert any("requested" in w.lower() or "target" in w.lower() or "ultra-low-size" in w.lower() for w in job["warnings"])
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 1


def test_repair_corrupt_pdf(client, sample_files):
    with open(sample_files["corrupt"], "rb") as f:
        r = client.post("/api/pdf/repair", files={"file": ("corrupt.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "failed"
    assert job["error_message"]


def test_ocr_reports_honest_status(client, sample_files):
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/ocr", files={"file": ("multi.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    # Either succeeds (if Tesseract is installed) or fails explicitly explaining Tesseract is missing
    assert job["status"] in ("completed", "failed")
    if job["status"] == "failed":
        assert "tesseract" in job["error_message"].lower()

