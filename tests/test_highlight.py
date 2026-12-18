"""Highlight boxes: finding values among words, and drawing. No API key needed."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymupdf
import pytest
from PIL import Image, ImageChops

from invoiceai import highlight, reader
from invoiceai.highlight import Word

LINES = [
    "Nimbus Cloud Services",
    "Invoice No: NCS-2026-117",
    "Date: 01/12/2026",
    "Hosting, Dec 1 x 24,000.00 24,000.00",
    "Subtotal 24,000.00",
    "GST 4,104.00",
    "Total 29,904.00",
]


def words_from(lines):
    out = []
    for i, line in enumerate(lines):
        x = 10.0
        for tok in line.split():
            out.append(Word(tok, x, 20.0 * i, x + 8 * len(tok), 20.0 * i + 12, i))
            x += 8 * len(tok) + 6
    return out


W = words_from(LINES)


def test_total_is_found_on_the_total_line_not_the_subtotal_line():
    (box,) = highlight.find_boxes(W, "total", 29904.0)
    assert box[1] == 20.0 * 6                                    # the "Total" line
    (box,) = highlight.find_boxes(W, "subtotal", 24000.0)
    assert box[1] == 20.0 * 4                                    # the "Subtotal" line, not the line item


def test_text_and_date_are_found_across_several_words():
    (box,) = highlight.find_boxes(W, "vendor", "Nimbus Cloud Services")
    assert box[0] == 10.0 and box[2] > 100                       # three words, one box
    (box,) = highlight.find_boxes(W, "invoice_number", "ncs-2026-117")
    assert box[1] == 20.0
    (box,) = highlight.find_boxes(W, "invoice_date", "2026-12-01")
    assert box[1] == 40.0


def test_a_value_that_is_not_on_the_page_gets_no_box():
    assert highlight.find_boxes(W, "total", 31000.0) == []
    assert highlight.find_boxes(W, "vendor", "Somebody Else Ltd") == []
    assert highlight.find_boxes(W, "total", None) == []


def test_annotate_reports_found_and_missing_and_changes_pixels():
    page = highlight.Page(Image.new("RGB", (400, 200), "white"), W, "drawn")
    pngs, located, missing = highlight.annotate([page], {"total": 29904.0, "tax": 999.0})
    assert located == ["Total"] and missing == ["Tax"]
    img = Image.open(io.BytesIO(pngs[0]))
    changed = ImageChops.difference(img, Image.new("RGB", (400, 200), "white")).getbbox()
    assert changed is not None and changed[1] >= 100             # drawn around the Total line, nowhere else


def _pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    for i, line in enumerate(LINES):
        page.insert_text((60, 80 + 24 * i), line, fontsize=12)
    return doc.tobytes()


def test_digital_pdf_uses_the_text_layer_and_boxes_land_on_the_value():
    pages = highlight.load_pages(_pdf(), "a.pdf")
    assert pages and pages[0].source == "pdf-text"
    (box,) = highlight.find_boxes(pages[0].words, "total", 29904.0)
    k = highlight.PREVIEW_DPI / 72
    assert abs(box[1] / k - (80 + 24 * 6 - 10)) < 14             # near the sixth text line


@pytest.mark.skipif(not reader.tesseract_available(), reason="Tesseract is not installed")
def test_tilted_scan_is_straightened_and_value_is_found_with_tesseract():
    page = pymupdf.open(stream=_pdf(), filetype="pdf")[0]
    img = Image.open(io.BytesIO(page.get_pixmap(dpi=200).tobytes("png"))).convert("L")
    img = img.rotate(2.0, expand=True, fillcolor=255)             # a slightly tilted photo
    buf = io.BytesIO(); img.save(buf, format="PNG")
    pages = highlight.load_pages(buf.getvalue(), "scan.png")
    assert pages[0].source == "tesseract"
    assert highlight.find_boxes(pages[0].words, "total", 29904.0)
