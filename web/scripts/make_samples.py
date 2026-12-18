"""Draw the 4 bundled sample invoices from src/lib/sample-invoices.json.

    ..\\.venv\\Scripts\\python.exe scripts\\make_samples.py      (run from the web folder)

Needs reportlab and pymupdf (both are in the Streamlit app's .venv). Writes the files and a
small thumbnail of each into public/samples/. All companies are made up.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import pymupdf
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

WEB = Path(__file__).resolve().parents[1]
OUT = WEB / "public" / "samples"
OUT.mkdir(parents=True, exist_ok=True)
INK, MUTED, RULE = (0.08, 0.14, 0.16), (0.32, 0.39, 0.42), (0.83, 0.88, 0.89)


def fmt(n: float) -> str:
    return f"{n:,.2f}"


def draw(s: dict) -> bytes:
    d = s["data"]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    x0, x1 = 50, w - 50
    y = h - 60

    c.setFillColorRGB(*INK)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(x0, y, d["vendor_name"])
    c.setFont("Helvetica", 9)
    c.setFillColorRGB(*MUTED)
    c.drawString(x0, y - 16, d["vendor_address"])
    c.setFont("Helvetica-Bold", 22)
    c.setFillColorRGB(*INK)
    c.drawRightString(x1, y, "RECEIPT" if s["id"] == "fernway" else "INVOICE")

    y -= 60
    c.setFont("Helvetica", 10)
    meta = [("Invoice no.", d["invoice_number"]), ("Date", d["invoice_date"])]
    if d["due_date"]:
        meta.append(("Due date", d["due_date"]))
    meta.append(("Terms", d["payment_terms"]))
    for label, value in meta:
        c.setFillColorRGB(*MUTED)
        c.drawString(x0, y, label)
        c.setFillColorRGB(*INK)
        c.drawString(x0 + 80, y, value)
        y -= 15
    c.setFillColorRGB(*MUTED)
    c.drawRightString(x1, y + 15 * len(meta), "Bill to")
    c.setFillColorRGB(*INK)
    c.drawRightString(x1, y + 15 * len(meta) - 15, "Demo Customer Pvt Ltd")

    y -= 25
    cols = [x0, x0 + 270, x0 + 340, x1]
    c.setFont("Helvetica-Bold", 9)
    c.drawString(cols[0], y, "Description")
    c.drawRightString(cols[1] + 40, y, "Qty")
    c.drawRightString(cols[2] + 60, y, "Unit price")
    c.drawRightString(cols[3], y, f"Amount ({d['currency']})")
    y -= 6
    c.setStrokeColorRGB(*RULE)
    c.line(x0, y, x1, y)
    c.setFont("Helvetica", 10)
    for li in d["line_items"]:
        y -= 18
        c.drawString(cols[0], y, li["description"])
        c.drawRightString(cols[1] + 40, y, f"{li['quantity']:g}")
        c.drawRightString(cols[2] + 60, y, fmt(li["unit_price"]))
        c.drawRightString(cols[3], y, fmt(li["amount"]))
    y -= 10
    c.line(x0, y, x1, y)

    tax_label = "GST 5%" if s["id"] == "fernway" else ("Tax" if d["tax"] == 0 else f"Tax {round(d['tax'] / d['subtotal'] * 100)}%")
    for label, value, bold in [("Subtotal", d["subtotal"], False), (tax_label, d["tax"], False),
                               (f"Total ({d['currency']})", d["total"], True)]:
        y -= 18
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 10)
        c.drawRightString(cols[2] + 60, y, label)
        c.drawRightString(cols[3], y, fmt(value))

    c.setFont("Helvetica", 8)
    c.setFillColorRGB(*MUTED)
    c.drawString(x0, 50, "Sample document made for the InvoiceAI demo. Not a real invoice.")
    c.showPage()
    c.save()
    return buf.getvalue()


def main() -> None:
    samples = json.loads((WEB / "src" / "lib" / "sample-invoices.json").read_text(encoding="utf-8"))
    for s in samples:
        pdf = draw(s)
        page = pymupdf.open(stream=pdf, filetype="pdf")[0]
        if s["type"] == "image/png":
            (OUT / s["file"]).write_bytes(page.get_pixmap(dpi=110).tobytes("png"))
        else:
            (OUT / s["file"]).write_bytes(pdf)
        thumb = page.get_pixmap(dpi=40, clip=pymupdf.Rect(0, 0, 595, 420))
        (OUT / f"{s['id']}-thumb.png").write_bytes(thumb.tobytes("png"))
        hero = page.get_pixmap(dpi=110, clip=pymupdf.Rect(0, 0, 595, 420))
        (OUT / f"{s['id']}-hero.png").write_bytes(hero.tobytes("png"))
        print("wrote", s["file"])


if __name__ == "__main__":
    main()
