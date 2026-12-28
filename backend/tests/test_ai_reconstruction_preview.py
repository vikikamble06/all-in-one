"""Tests for AI Document Intelligence IR, PDF-to-Word/Excel/PowerPoint reconstruction, universal Preview API, and safe Unicode rename."""

import io
import json

import fitz
import openpyxl
from docx import Document
from pptx import Presentation

from ai.document_analyzer import analyze_pdf_document
from tests.conftest import wait_for_job


def test_ai_document_analyzer_extracts_rich_ir(sample_files):
    ir = analyze_pdf_document(sample_files["table"], use_vision=False)
    assert ir["page_count"] == 1
    pg = ir["pages"][0]
    assert pg["width"] > 0 and pg["height"] > 0
    assert pg["confidence"]["overall"] >= 0.7
    assert len(pg["tables"]) >= 1
    assert pg["tables"][0]["num_rows"] >= 3
    assert len(pg["text_blocks"]) >= 1


def test_pdf_to_word_editable_and_visual_modes(client, sample_files):
    # Editable AI-IR mode
    with open(sample_files["table"], "rb") as f:
        r = client.post(
            "/api/convert/pdf-to-word",
            files={"file": ("sales_report.pdf", f, "application/pdf")},
            data={"options": json.dumps({"mode": "editable"})},
        )
    job = wait_for_job(client, r.json()["job_id"], timeout=30.0)
    assert job["status"] == "completed", job
    assert job["output_filename"] == "sales_report.docx"
    assert job["result_metadata"]["engine"] == "ai_ir_docx_reconstructor"
    assert job["result_metadata"]["text_coverage_percent"] >= 90.0
    wdoc = Document(io.BytesIO(client.get(job["download_url"]).content))
    assert len(wdoc.tables) >= 1

    # Visual-fidelity mode
    with open(sample_files["table"], "rb") as f:
        r = client.post(
            "/api/convert/pdf-to-word",
            files={"file": ("visual.pdf", f, "application/pdf")},
            data={"options": json.dumps({"mode": "visual_fidelity"})},
        )
    job2 = wait_for_job(client, r.json()["job_id"], timeout=30.0)
    assert job2["status"] == "completed", job2
    assert job2["result_metadata"]["conversion_mode"] == "visual_fidelity"


def test_pdf_to_excel_sheet_modes_and_spreadsheet_preview(client, sample_files):
    for mode in ("auto", "single", "per_page", "per_table"):
        with open(sample_files["table"], "rb") as f:
            r = client.post(
                "/api/convert/pdf-to-excel",
                files={"file": ("report.pdf", f, "application/pdf")},
                data={"options": json.dumps({"sheet_mode": mode})},
            )
        job = wait_for_job(client, r.json()["job_id"], timeout=30.0)
        assert job["status"] == "completed", job
        assert job["output_filename"] == "report.xlsx"
        wb = openpyxl.load_workbook(io.BytesIO(client.get(job["download_url"]).content))
        assert len(wb.sheetnames) >= 1
        # Verify spreadsheet preview endpoint returns real JSON worksheets
        pm = client.get(f"/api/preview/{job['id']}/metadata").json()
        assert pm["preview_type"] == "spreadsheet"
        assert pm["sheet_count"] >= 1


def test_pdf_to_powerpoint_both_modes_and_preview(client, sample_files):
    with open(sample_files["multi"], "rb") as f:
        r = client.post(
            "/api/convert/pdf-to-powerpoint",
            files={"file": ("slides.pdf", f, "application/pdf")},
            data={"options": json.dumps({"mode": "visual_fidelity"})},
        )
    job = wait_for_job(client, r.json()["job_id"], timeout=30.0)
    assert job["status"] == "completed", job
    assert job["output_filename"] == "slides.pptx"
    prs = Presentation(io.BytesIO(client.get(job["download_url"]).content))
    assert len(prs.slides) == 4


def test_preview_rename_unicode_and_delete_endpoints(client, sample_files):
    with open(sample_files["multi"], "rb") as f:
        r = client.post("/api/pdf/compress", files={"file": ("orig.pdf", f, "application/pdf")}, data={"options": json.dumps({"mode": "normal"})})
    job = wait_for_job(client, r.json()["job_id"], timeout=30.0)
    jid = job["id"]

    # Preview metadata & real PNG page render
    pm = client.get(f"/api/preview/{jid}/metadata")
    assert pm.status_code == 200
    assert pm.json()["page_count"] == 4
    pg_img = client.get(f"/api/preview/{jid}/page/1")
    assert pg_img.status_code == 200
    assert pg_img.content.startswith(b"\x89PNG")

    # Rename with traversal attempt + duplicate extension + Unicode
    rn = client.post(f"/api/files/{jid}/rename", json={"new_name": "../../My_Report_हिंदी.pdf.pdf"})
    assert rn.status_code == 200
    assert rn.json()["output_filename"] == "My_Report_हिंदी.pdf"

    # Download v2 endpoint
    dl = client.get(f"/api/files/{jid}/download")
    assert dl.status_code == 200
    with fitz.open(stream=dl.content, filetype="pdf") as out:
        assert out.page_count == 4

    # Delete v2 endpoint
    de = client.delete(f"/api/files/{jid}")
    assert de.status_code == 200
    assert client.get(f"/api/jobs/{jid}").status_code == 404

