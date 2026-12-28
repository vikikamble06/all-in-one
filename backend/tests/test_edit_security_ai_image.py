"""Tests for Edit, Security, AI Intelligence, Image Utilities, Auth, and Validation."""

import io
import json
import zipfile

import fitz
from PIL import Image

from tests.conftest import wait_for_job


def test_edit_rotate_numbers_watermark_crop_forms(client, sample_files):
    # Rotate
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/rotate", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"angle": 90, "pages": "1"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out[0].rotation == 90

    # Page numbers
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/page-numbers", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"format": "Page {n}/{total}"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert "Page 1/4" in out[0].get_text("text")

    # Watermark
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/watermark", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"text": "DRAFT"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 4

    # Crop
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/crop", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"unit": "pt", "top": 20, "bottom": 20, "left": 20, "right": 20})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out[0].rect.width < 612

    # Edit PDF (add text + highlight + shape)
    ops = [
        {"type": "text", "page": 1, "x": 80, "y": 300, "text": "Edited Annotation", "color": "#4f46e5"},
        {"type": "rect", "page": 1, "x": 70, "y": 280, "width": 180, "height": 35, "color": "#000000"},
    ]
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/edit", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"operations": ops})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert "Edited Annotation" in out[0].get_text("text")

    # Forms inspect + fill
    with open(sample_files["form"], "rb") as f:
        ins = client.post("/api/pdf/inspect", files={"file": ("form.pdf", f, "application/pdf")}).json()
    assert len(ins["form_fields"]) == 1
    assert ins["form_fields"][0]["name"] == "ApplicantName"

    with open(sample_files["form"], "rb") as f:
        r = client.post(
            "/api/pdf/forms",
            files={"file": ("form.pdf", f, "application/pdf")},
            data={"options": json.dumps({"fill_values": {"ApplicantName": "Alice Smith"}})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job


def test_security_protect_unlock_sign_redact_compare(client, sample_files):
    # Protect
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/security/protect", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"user_password": "MyPassword1"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    enc_bytes = client.get(job["download_url"]).content
    with fitz.open(stream=enc_bytes, filetype="pdf") as out:
        assert out.is_encrypted
        assert not out.authenticate("wrong")
        assert out.authenticate("MyPassword1")

    # Unlock with WRONG password -> MUST fail
    with open(sample_files["encrypted"], "rb") as f:
        r = client.post("/api/security/unlock", files={"file": ("enc.pdf", f, "application/pdf")}, data={"options": json.dumps({"password": "wrongpassword"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "failed"

    # Unlock with RIGHT password -> succeeds
    with open(sample_files["encrypted"], "rb") as f:
        r = client.post("/api/security/unlock", files={"file": ("enc.pdf", f, "application/pdf")}, data={"options": json.dumps({"password": "Secret123"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert not out.is_encrypted

    # Sign PDF
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/security/sign", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"signer_name": "Jane Doe", "page": 1})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert "Jane Doe" in out[0].get_text("text")

    # Redact PDF -> verify underlying text is PERMANENTLY removed
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/security/redact", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"terms": "SSN-123-45-6789"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    assert job["result_metadata"]["verified_clean"] is True
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        all_txt = "\n".join(p.get_text("text") for p in out)
        assert "SSN-123-45-6789" not in all_txt

    # Compare PDF
    with open(sample_files["multi"], "rb") as f1, open(sample_files["multi_v2"], "rb") as f2:
        r = client.post("/api/pdf/compare", files=[("files", ("a.pdf", f1, "application/pdf")), ("files", ("b.pdf", f2, "application/pdf"))])
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    assert job["result_metadata"]["visual_diff_pages"] >= 1


def test_ai_and_markdown(client, sample_files):
    # Summarize (extractive fallback when no AI_API_KEY)
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/ai/summarize", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"detail": "short"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    assert len(job["result_metadata"]["summary"]) > 20

    # Q&A grounded in document
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/ai/summarize", files={"file": ("multi.pdf", f, "application/pdf")}, data={"options": json.dumps({"question": "December delivery"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    assert "December" in job["result_metadata"]["summary"]

    # PDF to Markdown
    with open(sample_files["table"], "rb") as f:
        r = client.post("/api/ai/to-markdown", files={"file": ("table.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    md = client.get(job["download_url"]).text
    assert "Sales Report" in md


def test_image_utilities_and_extract(client, sample_files):
    # Compress image
    with open(sample_files["jpg"], "rb") as f:
        r = client.post("/api/image/compress", files={"file": ("photo.jpg", f, "image/jpeg")}, data={"options": json.dumps({"quality": 50})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    img_out = Image.open(io.BytesIO(client.get(job["download_url"]).content))
    assert img_out.size == (800, 600)

    # Convert PNG -> WebP preserving alpha
    with open(sample_files["png"], "rb") as f:
        r = client.post("/api/image/convert", files={"file": ("t.png", f, "image/png")}, data={"options": json.dumps({"target_format": "webp"})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    img_out = Image.open(io.BytesIO(client.get(job["download_url"]).content))
    assert img_out.format == "WEBP"

    # Resize image
    with open(sample_files["jpg"], "rb") as f:
        r = client.post("/api/image/resize", files={"file": ("photo.jpg", f, "image/jpeg")}, data={"options": json.dumps({"width": 400, "maintain_aspect": True})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    img_out = Image.open(io.BytesIO(client.get(job["download_url"]).content))
    assert img_out.size == (400, 300)

    # Crop image
    with open(sample_files["jpg"], "rb") as f:
        r = client.post("/api/image/crop", files={"file": ("photo.jpg", f, "image/jpeg")}, data={"options": json.dumps({"x": 100, "y": 100, "width": 300, "height": 200})})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    img_out = Image.open(io.BytesIO(client.get(job["download_url"]).content))
    assert img_out.size == (300, 200)

    # Extract images from PDF
    with open(sample_files["with_image"], "rb") as f:
        r = client.post("/api/image/extract-from-pdf", files={"file": ("w.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    assert job["result_metadata"]["extracted_count"] == 1


def test_security_validations_and_health(client, sample_files):
    # Health check
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"
    assert h.headers.get("X-Content-Type-Options") == "nosniff"

    # Empty file rejected
    with open(sample_files["empty"], "rb") as f:
        r = client.post("/api/pdf/compress", files={"file": ("empty.pdf", f, "application/pdf")})
    assert r.status_code == 400

    # Fake/disguised executable rejected by magic byte check
    with open(sample_files["fake"], "rb") as f:
        r = client.post("/api/pdf/compress", files={"file": ("fake.pdf", f, "application/pdf")})
    assert r.status_code == 400

    # Unsupported extension rejected
    r = client.post("/api/pdf/compress", files={"file": ("malware.exe", io.BytesIO(b"MZ1234"), "application/octet-stream")})
    assert r.status_code == 400

    # Nonexistent job returns 404
    assert client.get("/api/jobs/nonexistent-id").status_code == 404

    # Register & login auth flow
    reg = client.post("/api/auth/register", json={"email": "pytest-user@example.com", "password": "StrongPassword9!", "full_name": "Py Test"})
    assert reg.status_code in (201, 409)
    login = client.post("/api/auth/login", json={"email": "pytest-user@example.com", "password": "StrongPassword9!"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "pytest-user@example.com"

    # OpenAPI schema contains all tool routes
    paths = client.get("/openapi.json").json()["paths"]
    for required in [
        "/api/pdf/merge", "/api/pdf/split", "/api/pdf/remove-pages", "/api/pdf/extract-pages",
        "/api/pdf/organize", "/api/pdf/compress", "/api/pdf/repair", "/api/pdf/ocr",
        "/api/convert/to-pdf", "/api/convert/pdf-to-jpg", "/api/convert/pdf-to-word",
        "/api/convert/pdf-to-excel", "/api/convert/pdf-to-powerpoint", "/api/convert/pdf-to-pdfa",
        "/api/pdf/rotate", "/api/pdf/page-numbers", "/api/pdf/watermark", "/api/pdf/crop",
        "/api/pdf/edit", "/api/pdf/forms", "/api/security/protect", "/api/security/unlock",
        "/api/security/sign", "/api/security/redact", "/api/pdf/compare",
        "/api/ai/summarize", "/api/ai/translate", "/api/ai/to-markdown",
        "/api/image/compress", "/api/image/convert", "/api/image/resize", "/api/image/crop",
    ]:
        assert required in paths, f"Missing route: {required}"

