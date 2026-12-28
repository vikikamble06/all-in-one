"""Shared pytest fixtures generating real valid PDFs, images, DOCX, XLSX, PPTX, encrypted PDF, and corrupted files."""

import io
import time
from pathlib import Path

import fitz
import openpyxl
import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.util import Inches
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

from app.database import init_db
from app.main import app


@pytest.fixture(scope="session")
def client():
    init_db()
    with TestClient(app) as c:
        yield c


def wait_for_job(client: TestClient, job_id: str, timeout: float = 20.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/jobs/{job_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("completed", "failed", "cancelled", "expired"):
            return data
        time.sleep(0.1)
    raise TimeoutError(f"Job {job_id} did not finish within {timeout}s")


@pytest.fixture(scope="session")
def sample_files(tmp_path_factory) -> dict:
    d: Path = tmp_path_factory.mktemp("pdf_master_fixtures")

    # 1. Multi-page PDF with text and heading
    p_multi = d / "multi.pdf"
    doc = fitz.open()
    for i in range(1, 5):
        page = doc.new_page(width=612, height=792)
        page.insert_text(fitz.Point(50, 72), f"Chapter {i}: Executive Summary", fontsize=20, fontname="helv")
        page.insert_text(
            fitz.Point(50, 120),
            f"This is page {i} of the sample PDF document. It contains important quarterly revenue figures and secret token SSN-123-45-6789.",
            fontsize=11,
            fontname="helv",
        )
        page.insert_text(
            fitz.Point(50, 160),
            "The project timeline requires final delivery before December 31 and thorough verification of all outputs.",
            fontsize=11,
            fontname="helv",
        )
    doc.save(str(p_multi))
    doc.close()

    # 2. Modified PDF for comparison
    p_multi_v2 = d / "multi_v2.pdf"
    doc = fitz.open()
    for i in range(1, 4):
        page = doc.new_page(width=612, height=792)
        page.insert_text(fitz.Point(50, 72), f"Chapter {i}: Updated Summary", fontsize=20, fontname="helv")
        page.insert_text(fitz.Point(50, 120), f"Updated text on page {i} with revised revenue target.", fontsize=11, fontname="helv")
    doc.save(str(p_multi_v2))
    doc.close()

    # 3. PDF with structured table (generated via ReportLab)
    p_table = d / "table.pdf"
    styles = getSampleStyleSheet()
    rl = SimpleDocTemplate(str(p_table), pagesize=LETTER)
    tbl = Table(
        [
            ["Item", "Qty", "Price"],
            ["Widget A", "10", "$100"],
            ["Widget B", "5", "$250"],
        ]
    )
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
    rl.build([Paragraph("Sales Report", styles["Heading1"]), Paragraph("Quarterly summary below.", styles["Normal"]), tbl])

    # 4. PDF with large embedded image (for compression & image extraction testing)
    p_img_pdf = d / "with_image.pdf"
    big_img = Image.new("RGB", (1400, 1000))
    draw = ImageDraw.Draw(big_img)
    for y in range(0, 1000, 20):
        draw.rectangle([0, y, 1400, y + 20], fill=((y * 3) % 255, (y * 5) % 255, (y * 7) % 255))
    img_buf = io.BytesIO()
    big_img.save(img_buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=612, height=440)
    page.insert_image(fitz.Rect(20, 20, 592, 420), stream=img_buf.getvalue())
    page.insert_text(fitz.Point(30, 30), "Image-heavy test PDF", fontsize=12)
    doc.save(str(p_img_pdf))
    doc.close()

    # 5. Encrypted PDF
    p_enc = d / "encrypted.pdf"
    doc = fitz.open(str(p_multi))
    doc.save(str(p_enc), encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="Secret123", owner_pw="Owner456")
    doc.close()

    # 6. Corrupted PDF
    p_corrupt = d / "corrupt.pdf"
    p_corrupt.write_bytes(b"%PDF-1.4\nnot valid pdf objects %%corrupt")

    # 7. Empty file
    p_empty = d / "empty.pdf"
    p_empty.write_bytes(b"")

    # 8. Invalid disguised executable file
    p_fake = d / "fake.pdf"
    p_fake.write_bytes(b"MZ\x90\x00not a pdf at all")

    # 9. Standalone images
    p_jpg = d / "photo.jpg"
    im_jpg = Image.new("RGB", (800, 600), (70, 130, 220))
    ImageDraw.Draw(im_jpg).rectangle([100, 100, 400, 400], fill=(240, 200, 80))
    im_jpg.save(p_jpg, format="JPEG", quality=92)

    p_png = d / "transparent.png"
    im_png = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(im_png).ellipse([50, 50, 350, 250], fill=(120, 60, 220, 200))
    im_png.save(p_png, format="PNG")

    # 10. DOCX with heading and bordered table
    p_docx = d / "sample.docx"
    wdoc = Document()
    wdoc.add_heading("Project Specification", level=1)
    wdoc.add_paragraph("This Word document tests real DOCX-to-PDF conversion with tables and borders.")
    wtbl = wdoc.add_table(rows=2, cols=2)
    wtbl.style = "Table Grid"
    wtbl.cell(0, 0).text = "Phase"
    wtbl.cell(0, 1).text = "Status"
    wtbl.cell(1, 0).text = "Backend"
    wtbl.cell(1, 1).text = "Complete"
    wdoc.save(str(p_docx))

    # 11. XLSX with multiple sheets
    p_xlsx = d / "sample.xlsx"
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Revenue"
    ws1.append(["Month", "Amount"])
    ws1.append(["Jan", 12000])
    ws1.append(["Feb", 15500])
    ws2 = wb.create_sheet("Expenses")
    ws2.append(["Category", "Cost"])
    ws2.append(["Cloud", 450])
    wb.save(str(p_xlsx))

    # 12. PPTX with slide text and image
    p_pptx = d / "sample.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    tb = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1.5))
    tb.text_frame.text = "PDF Master Pro Pitch Deck"
    slide.shapes.add_picture(str(p_jpg), Inches(1), Inches(2.6), width=Inches(4))
    prs.save(str(p_pptx))

    # 13. PDF with form field
    p_form = d / "form.pdf"
    doc = fitz.open()
    pg = doc.new_page(width=612, height=792)
    pg.insert_text(fitz.Point(72, 90), "Applicant Name:", fontsize=12)
    w = fitz.Widget()
    w.field_name = "ApplicantName"
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = fitz.Rect(200, 74, 420, 100)
    w.field_value = ""
    pg.add_widget(w)
    doc.save(str(p_form))
    doc.close()

    return {
        "multi": p_multi,
        "multi_v2": p_multi_v2,
        "table": p_table,
        "with_image": p_img_pdf,
        "encrypted": p_enc,
        "corrupt": p_corrupt,
        "empty": p_empty,
        "fake": p_fake,
        "jpg": p_jpg,
        "png": p_png,
        "docx": p_docx,
        "xlsx": p_xlsx,
        "pptx": p_pptx,
        "form": p_form,
    }

