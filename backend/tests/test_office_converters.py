"""High-fidelity native Office-to-PDF conversion tests (PowerPoint, Word, Excel)."""

import fitz
import openpyxl
from docx import Document
from docx.shared import Inches, RGBColor
from openpyxl.styles import Border, Font, PatternFill, Side
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as PptRGB
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches as PptIn, Pt as PptPt

from tests.conftest import wait_for_job


def _make_rich_pptx(path):
    prs = Presentation()
    # Widescreen 16:9 (13.333 x 7.5 in = 960 x 540 pt)
    prs.slide_width = PptIn(13.333)
    prs.slide_height = PptIn(7.5)

    # Slide 1: Custom dark background, title, subtitle, colored shape
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s1.background.fill
    bg.solid()
    bg.fore_color.rgb = PptRGB(24, 34, 68)
    tb = s1.shapes.add_textbox(PptIn(0.8), PptIn(1.2), PptIn(10), PptIn(1.5))
    tf = tb.text_frame
    p = tf.paragraphs[0]
    p.text = "Quarterly Board Presentation"
    p.font.size = PptPt(40)
    p.font.bold = True
    p.font.color.rgb = PptRGB(255, 255, 255)
    shape = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptIn(0.8), PptIn(3.5), PptIn(4.2), PptIn(1.2))
    shape.fill.solid()
    shape.fill.fore_color.rgb = PptRGB(124, 58, 237)
    shape.text = "Revenue Growth +38%"

    # Slide 2: Table + Native Chart + Image
    s2 = prs.slides.add_slide(prs.slide_layouts[6])
    tbl = s2.shapes.add_table(3, 2, PptIn(0.6), PptIn(0.8), PptIn(5.2), PptIn(2.2)).table
    tbl.cell(0, 0).text = "Region"
    tbl.cell(0, 1).text = "Sales"
    tbl.cell(1, 0).text = "North America"
    tbl.cell(1, 1).text = "$420K"
    tbl.cell(2, 0).text = "Europe"
    tbl.cell(2, 1).text = "$310K"

    chart_data = CategoryChartData()
    chart_data.categories = ["Q1", "Q2", "Q3"]
    chart_data.add_series("Revenue", (120, 180, 240))
    s2.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, PptIn(6.2), PptIn(0.8), PptIn(6.2), PptIn(3.8), chart_data)

    img_path = path.parent / "_ppt_logo.png"
    im = Image.new("RGB", (300, 120), (59, 130, 246))
    ImageDraw.Draw(im).rectangle([20, 20, 280, 100], fill=(250, 204, 21))
    im.save(img_path)
    s2.shapes.add_picture(str(img_path), PptIn(0.6), PptIn(3.8), width=PptIn(3.2))

    prs.save(str(path))
    return path


def _make_rich_docx(path):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.8)
    sec.bottom_margin = Inches(0.8)
    sec.header.paragraphs[0].text = "PDF Master Pro — Confidential Header"
    sec.footer.paragraphs[0].text = "Official Verification Footer"

    h = doc.add_heading("Annual Engineering Specification", level=1)
    h.runs[0].font.color.rgb = RGBColor(79, 70, 229)
    p = doc.add_paragraph()
    r1 = p.add_run("Bold requirement: ")
    r1.bold = True
    p.add_run("Native Office rendering must preserve margins, headers, footers, colors, and borders.")

    tbl = doc.add_table(rows=3, cols=3)
    tbl.style = "Table Grid"
    for r_i, row_vals in enumerate([["Module", "Engine", "Status"], ["Word", "Native", "Verified"], ["Excel", "Native", "Verified"]]):
        for c_i, val in enumerate(row_vals):
            tbl.cell(r_i, c_i).text = val

    doc.add_page_break()
    doc.add_heading("Section Two — Second Page", level=2)
    doc.add_paragraph("This paragraph verifies multi-page pagination and section preservation.")
    doc.save(str(path))
    return path


def _make_rich_xlsx(path):
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Summary"
    ws1.page_setup.orientation = ws1.ORIENTATION_LANDSCAPE
    thin = Side(border_style="thin", color="334155")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")

    ws1.merge_cells("A1:C1")
    ws1["A1"] = "Quarterly Financial Summary"
    ws1["A1"].font = Font(bold=True, size=14)
    for col, title in enumerate(["Item", "Units", "Total"], start=1):
        c = ws1.cell(row=2, column=col, value=title)
        c.fill = hdr_fill
        c.font = Font(bold=True, color="FFFFFF")
        c.border = border
    ws1.append(["Product Alpha", 10, "=B3*25"])
    ws1.append(["Product Beta", 15, "=B4*40"])
    ws1.append(["Grand Total", "=SUM(B3:B4)", "=SUM(C3:C4)"])
    ws1.column_dimensions["A"].width = 24
    ws1.column_dimensions["B"].width = 14
    ws1.column_dimensions["C"].width = 16

    ws2 = wb.create_sheet("Notes")
    ws2["A1"] = "Assumptions"
    ws2["A2"] = "All currency values are in USD."
    wb.save(str(path))
    return path


def test_native_powerpoint_to_pdf_endpoint(client, tmp_path):
    pptx = _make_rich_pptx(tmp_path / "board_deck.pptx")
    with open(pptx, "rb") as f:
        resp = client.post(
            "/api/convert/powerpoint-to-pdf",
            files={"file": ("board_deck.pptx", f, "application/vnd.openxmlformats-officedocument.presentationml.presentation")},
        )
    assert resp.status_code == 200
    job = wait_for_job(client, resp.json()["job_id"], timeout=60.0)
    assert job["status"] == "completed", job
    m = job["result_metadata"]
    assert m["conversion_engine"] in ("microsoft_powerpoint", "libreoffice")
    assert m["pdf_valid"] is True
    assert job["output_filename"] == "board_deck.pdf"
    assert m["page_count"] == 2
    assert m["text_coverage_percent"] >= 90.0

    dl = client.get(job["download_url"])
    with fitz.open(stream=dl.content, filetype="pdf") as out:
        assert out.page_count == 2
        # Verify widescreen 16:9 slide aspect ratio (~960x540 pt) preserved!
        assert abs(out[0].rect.width - 960.0) < 5
        assert abs(out[0].rect.height - 540.0) < 5
        assert "Quarterly Board Presentation" in out[0].get_text("text")
        assert "North America" in out[1].get_text("text")


def test_native_word_to_pdf_endpoint(client, tmp_path):
    docx = _make_rich_docx(tmp_path / "engineering_spec.docx")
    with open(docx, "rb") as f:
        resp = client.post(
            "/api/convert/word-to-pdf",
            files={"file": ("engineering_spec.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    assert resp.status_code == 200
    job = wait_for_job(client, resp.json()["job_id"], timeout=60.0)
    assert job["status"] == "completed", job
    m = job["result_metadata"]
    assert m["conversion_engine"] in ("microsoft_word", "libreoffice")
    assert m["pdf_valid"] is True
    assert job["output_filename"] == "engineering_spec.pdf"
    assert m["page_count"] == 2
    assert m["text_coverage_percent"] >= 90.0

    dl = client.get(job["download_url"])
    with fitz.open(stream=dl.content, filetype="pdf") as out:
        txt_all = "\n".join(pg.get_text("text") for pg in out)
        assert "Confidential Header" in txt_all
        assert "Official Verification Footer" in txt_all
        assert "Section Two" in out[1].get_text("text")


def test_native_excel_to_pdf_endpoint(client, tmp_path):
    xlsx = _make_rich_xlsx(tmp_path / "financials.xlsx")
    with open(xlsx, "rb") as f:
        resp = client.post(
            "/api/convert/excel-to-pdf",
            files={"file": ("financials.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
    assert resp.status_code == 200
    job = wait_for_job(client, resp.json()["job_id"], timeout=60.0)
    assert job["status"] == "completed", job
    m = job["result_metadata"]
    assert m["conversion_engine"] in ("microsoft_excel", "libreoffice")
    assert m["pdf_valid"] is True
    assert job["output_filename"] == "financials.pdf"
    assert m["page_count"] >= 2

    dl = client.get(job["download_url"])
    with fitz.open(stream=dl.content, filetype="pdf") as out:
        txt_all = "\n".join(pg.get_text("text") for pg in out)
        # Verify formula calculated results (250, 600, 850) rendered natively!
        assert "250" in txt_all and "600" in txt_all and "850" in txt_all
        # Verify first sheet respected landscape orientation
        assert out[0].rect.width > out[0].rect.height
        assert "Assumptions" in txt_all

