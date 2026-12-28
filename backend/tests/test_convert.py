"""Tests for all Convert-to-PDF and Convert-from-PDF endpoints with real output verification."""

import io
import json
import zipfile

import fitz
import openpyxl
from docx import Document
from pptx import Presentation

from tests.conftest import wait_for_job


def test_images_docx_xlsx_pptx_html_to_pdf(client, sample_files):
    # Images to PDF
    with open(sample_files["jpg"], "rb") as f1, open(sample_files["png"], "rb") as f2:
        r = client.post(
            "/api/convert/to-pdf",
            files=[("files", ("a.jpg", f1, "image/jpeg")), ("files", ("b.png", f2, "image/png"))],
            data={"options": json.dumps({"page_size": "a4", "orientation": "auto", "margin_mm": 10})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 2

    # DOCX to PDF
    with open(sample_files["docx"], "rb") as f:
        r = client.post(
            "/api/convert/to-pdf",
            files=[("files", ("sample.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))],
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert "Project Specification" in out[0].get_text("text")

    # XLSX to PDF (multiple sheets)
    with open(sample_files["xlsx"], "rb") as f:
        r = client.post(
            "/api/convert/to-pdf",
            files=[("files", ("sample.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))],
            data={"options": json.dumps({"orientation": "landscape"})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 2

    # PPTX to PDF
    with open(sample_files["pptx"], "rb") as f:
        r = client.post(
            "/api/convert/to-pdf",
            files=[("files", ("sample.pptx", f, "application/vnd.openxmlformats-officedocument.presentationml.presentation"))],
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 1
        assert "Pitch Deck" in out[0].get_text("text")

    # HTML to PDF (with script tag safely stripped)
    r = client.post(
        "/api/convert/html-to-pdf",
        data={
            "html": "<h1>Safe Report</h1><script>alert('xss')</script><p>Hello World</p>",
            "options": json.dumps({"page_size": "a4"}),
        },
    )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        txt = out[0].get_text("text")
        assert "Safe Report" in txt
        assert "alert(" not in txt


def test_pdf_to_jpg_word_excel_ppt_pdfa(client, sample_files):
    # PDF to JPG (ZIP)
    with open(sample_files["multi"], "rb") as f:
        r = client.post(
            "/api/convert/pdf-to-jpg",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"dpi": 100, "pages": "1-2"})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with zipfile.ZipFile(io.BytesIO(client.get(job["download_url"]).content)) as zf:
        assert len(zf.namelist()) == 2

    # PDF to Word (editable DOCX preserving text & table)
    with open(sample_files["table"], "rb") as f:
        r = client.post("/api/convert/pdf-to-word", files={"file": ("table.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    wdoc = Document(io.BytesIO(client.get(job["download_url"]).content))
    full_wtext = " ".join(p.text for p in wdoc.paragraphs)
    assert "Sales Report" in full_wtext
    assert len(wdoc.tables) >= 1

    # PDF to Excel (detecting real table rows)
    with open(sample_files["table"], "rb") as f:
        r = client.post("/api/convert/pdf-to-excel", files={"file": ("table.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    wb = openpyxl.load_workbook(io.BytesIO(client.get(job["download_url"]).content))
    assert len(wb.sheetnames) >= 1
    ws = wb.active
    assert ws.max_row >= 2

    # PDF to PowerPoint (editable slides)
    with open(sample_files["multi"], "rb") as f:
        r = client.post(
            "/api/convert/pdf-to-powerpoint",
            files={"file": ("multi.pdf", f, "application/pdf")},
            data={"options": json.dumps({"mode": "editable"})},
        )
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    prs = Presentation(io.BytesIO(client.get(job["download_url"]).content))
    assert len(prs.slides) == 4

    # PDF to PDF/A
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/convert/pdf-to-pdfa", files={"file": ("multi.pdf", f, "application/pdf")})
    job = wait_for_job(client, r.json()["job_id"])
    assert job["status"] == "completed", job
    with fitz.open(stream=client.get(job["download_url"]).content, filetype="pdf") as out:
        assert out.page_count == 4

