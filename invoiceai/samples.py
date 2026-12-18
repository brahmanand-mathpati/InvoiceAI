"""A few made-up invoices so the screens can be tried without an API key.

They go through the REAL checks, so the flags you see are genuine.
"""
from __future__ import annotations

import uuid

from PIL import Image, ImageDraw, ImageFont

from . import checks, highlight, pipeline
from .schema import InvoiceData, LineItem


def _text(vendor, number, date_txt, items, sub, disc, tax, other, total) -> str:
    lines = [vendor, f"Invoice No: {number}" if number else "Invoice", f"Date: {date_txt}", ""]
    for d, q, p, a in items:
        lines.append(f"{d}   {q} x {p:,.2f}   {a:,.2f}")
    lines += ["", f"Subtotal {sub:,.2f}"]
    if disc:
        lines.append(f"Discount {disc:,.2f}")
    lines.append(f"GST {tax:,.2f}")
    if other:
        lines.append(f"Shipping {other:,.2f}")
    lines.append(f"Total {total:,.2f}")
    return "\n".join(lines)


def _make(vendor, number, iso, date_txt, items, disc, tax, other, total_override=None) -> dict:
    sub = sum(a for *_, a in items)
    total = total_override if total_override is not None else sub - disc + tax + other
    data = InvoiceData(
        vendor=vendor, invoice_number=number, invoice_date=iso, currency="INR",
        subtotal=sub, discount=disc or None, tax=tax, other_charges=other or None, total=total,
        line_items=[LineItem(description=d, quantity=q, unit_price=p, amount=a) for d, q, p, a in items],
    )
    text = _text(vendor, number, date_txt, items, sub, disc, tax, other, total)
    res = checks.run_checks(data, text)
    return {
        "id": uuid.uuid4().hex[:8], "filename": f"sample_{(number or 'no-number').lower()}.pdf",
        "status": "needs_review" if res.flagged else "ready", "reasons": res.reasons, "fields": res.fields,
        "data": data.model_dump(), "text": text, "method": "digital", "ocr_confidence": None,
        "seconds": 1.8, "retries": 0, "error": None, "sample": True,
    }


def sample_records() -> list[dict]:
    recs = [
        _make("Sharma Electricals", "SE-1021", "2026-11-03", "03/11/2026",
              [("LED panel 40W", 10, 650.0, 6500.0), ("Wiring kit", 4, 1200.0, 4800.0)], 300.0, 2034.0, 0.0),
        _make("Bluewave Logistics", "BL-88412", "2026-11-09", "09/11/2026",
              [("Freight Pune to Delhi", 1, 18500.0, 18500.0)], 0.0, 3330.0, 450.0),
        _make("Kaveri Stationers", "KS-5530", "2026-11-14", "14/11/2026",
              [("A4 paper ream", 40, 285.0, 11400.0), ("Gel pens box", 12, 140.0, 1680.0)], 0.0, 2354.4, 0.0),
        _make("Nimbus Cloud Services", "NCS-2026-117", "2026-12-01", "01/12/2026",
              [("Hosting, Dec", 1, 24000.0, 24000.0)], 1200.0, 4104.0, 0.0, total_override=29904.0),  # wrong total
        _make("Orchid Catering", None, "2026-12-05", "05/12/2026",   # missing invoice number
              [("Lunch boxes", 60, 220.0, 13200.0)], 0.0, 660.0, 0.0),
        _make("Sharma Electricals", "SE-1021", "2026-12-10", "10/12/2026",   # same number as the first: duplicate
              [("Switchboard", 6, 980.0, 5880.0)], 0.0, 1058.4, 0.0),
    ]
    pipeline.apply_duplicates(recs)
    return recs


def render_page(text: str, width: int = 794, height: int = 1000) -> highlight.Page:
    """Draw the sample invoice text on a white page. We know where every word goes, so the
    word positions are exact (real files get theirs from Tesseract or the PDF text layer)."""
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    head, body = ImageFont.load_default(size=30), ImageFont.load_default(size=19)
    words: list[highlight.Word] = []
    y = 70
    for i, line in enumerate(text.split("\n")):
        font, x = (head if i == 0 else body), 64.0
        for token in line.split():
            w = draw.textlength(token, font=font)
            draw.text((x, y), token, fill="#1C1B19", font=font)
            words.append(highlight.Word(token, x, y, x + w, y + font.size, i))
            x += w + draw.textlength(" ", font=font)
        y += 52 if i == 0 else 30
    return highlight.Page(img, words, "drawn")
