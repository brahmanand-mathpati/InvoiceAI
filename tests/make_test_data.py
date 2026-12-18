"""Generate fake invoices plus the answer key (labels.csv).

    python tests/make_test_data.py                # 100 invoices into tests/data/
    python tests/make_test_data.py --seed 7       # a different random set

Mix (default 100):
    70 digital PDFs   - real text inside the PDF
    30 scans          - slightly rotated + blurred + noisy; saved as JPG, PNG or image-only PDF
    10 wrong totals   - the printed total is deliberately wrong (spread over both groups)

Everything is made up. labels.csv holds the TRUE values for every file. For the 10
wrong-total files, `total` is the value PRINTED on the page (that is what an extractor
must copy) and wrong_total=1 tells the evaluator the checks must flag it.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageEnhance, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

VENDORS = [
    "Sharma Electricals", "Bluewave Logistics", "Kaveri Stationers", "Nimbus Cloud Services",
    "Orchid Catering", "Tara Office Supplies", "Vertex Hardware Pvt Ltd", "Lotus Printing Works",
    "Maple Courier Co", "Zenith Packaging Ltd", "Aarav Textiles", "Pioneer Auto Parts",
    "Greenleaf Organics", "Indus Software Labs", "Harbor Freight Services", "Sunrise Bakers",
    "Quantum IT Solutions", "Delta Tools & Dies", "Coastal Seafoods", "Himalaya Paper Mills",
    "Rapid Print Hub", "Anand Medical Stores", "Silverline Furniture", "Metro Cleaning Services",
    "Falcon Security Systems", "Ganga Dairy Products", "Crescent Travels", "Redwood Interiors",
    "Bright Ideas Marketing", "Evergreen Pest Control",
]
CUSTOMERS = ["Mehta & Sons Trading", "Kulkarni Enterprises", "Patel Infra Pvt Ltd", "D'Souza Clinic",
             "Reddy Retail Mart", "Iyer Consulting LLP"]
ITEMS = [
    "A4 paper ream", "LED panel 40W", "Courier charges", "Cloud hosting (monthly)", "Lunch boxes",
    "Packaging boxes", "Printer cartridge", "Steel brackets", "Cotton fabric (m)", "Brake pads set",
    "Organic rice 25kg", "Annual software licence", "Pallet transport", "Fresh bread tray",
    "Laptop bag", "Drill bits set", "Frozen prawns 5kg", "Notebook bundle", "Banner printing",
    "Consulting hours", "Office chair", "Cleaning service", "CCTV camera", "Milk crates", "Taxi fare",
    "Wall paint 20L", "Ad campaign", "Pest treatment",
]
INV_LABELS = ["Invoice No", "Invoice #", "Bill No", "Inv. No.", "Tax Invoice No"]
DATE_LABELS = ["Date", "Invoice Date", "Dated", "Bill Date"]
SUB_LABELS = ["Subtotal", "Sub Total", "Taxable value", "Total before tax"]
DISC_LABELS = ["Discount", "Less: Discount", "Trade discount"]
TAX_LABELS = ["GST @18%", "IGST 18%", "Tax (18%)", "GST 18%"]
OTHER_LABELS = ["Shipping", "Freight", "Handling charges", "Packing charges"]
TOTAL_LABELS = ["Total", "Grand Total", "Amount Payable", "Net Total", "Total Due"]


# ------------------------------------------------------------------ data
def money(x: float, style: int) -> str:
    """Format as 12,34,567.00 (Indian) or 1,234,567.00 (western)."""
    whole, frac = f"{x:.2f}".split(".")
    if style == 0 and len(whole) > 3:  # Indian grouping
        head, tail, parts = whole[:-3], whole[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        whole = ",".join(parts + [tail])
    elif style == 1:
        whole = f"{int(whole):,}"
    return f"{whole}.{frac}"


def make_invoice(rng: random.Random, today: date) -> dict:
    vendor = rng.choice(VENDORS)
    d = today - timedelta(days=rng.randint(3, 540))
    n = rng.randint(1, 9999)
    number = rng.choice([
        f"INV-{d.year}-{n:04d}", f"{''.join(w[0] for w in vendor.split()[:2]).upper()}/{n:05d}",
        f"{vendor.split()[0][:2].upper()}{rng.randint(1000, 99999)}", f"{d.year % 100}{d.month:02d}-{n:04d}",
    ])
    items = []
    for _ in range(rng.randint(1, 6)):
        qty = rng.randint(1, 20)
        price = rng.choice([rng.randint(40, 25000) * 1.0, rng.randint(40, 25000) + 0.5, rng.randint(400, 9000) + 0.25])
        items.append({"description": rng.choice(ITEMS), "quantity": qty,
                      "unit_price": round(price, 2), "amount": round(qty * price, 2)})
    subtotal = round(sum(i["amount"] for i in items), 2)
    discount = round(subtotal * rng.choice([0.05, 0.1, 0.15]), 2) if rng.random() < 0.35 else 0.0
    tax = round((subtotal - discount) * 0.18, 2)
    other = float(rng.choice([50, 120, 250, 400, 600])) if rng.random() < 0.3 else 0.0
    total = round(subtotal - discount + tax + other, 2)
    return dict(vendor=vendor, invoice_number=number, date=d, items=items, subtotal=subtotal,
                discount=discount, tax=tax, other=other, total=total, printed_total=total,
                customer=rng.choice(CUSTOMERS), wrong_total=0,
                style=rng.randint(0, 1), layout=rng.randint(0, 3),
                date_fmt=rng.choice(["%d/%m/%Y", "%d-%b-%Y", "%B %d, %Y", "%d %b %Y"]),
                labels=dict(inv=rng.choice(INV_LABELS), date=rng.choice(DATE_LABELS), sub=rng.choice(SUB_LABELS),
                            disc=rng.choice(DISC_LABELS), tax=rng.choice(TAX_LABELS),
                            other=rng.choice(OTHER_LABELS), total=rng.choice(TOTAL_LABELS)))


def break_total(rng: random.Random, inv: dict) -> None:
    inv["printed_total"] = round(inv["total"] + rng.choice([-1, 1]) * rng.randint(50, 4000), 2)
    inv["wrong_total"] = 1


# ------------------------------------------------------------------ PDF drawing (4 layouts)
def draw_pdf(inv: dict, path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    W, H = A4
    L = inv["labels"]; m = lambda v: "Rs. " + money(v, inv["style"]) if inv["layout"] % 2 else money(v, inv["style"])  # noqa: E731
    date_txt = inv["date"].strftime(inv["date_fmt"])
    lay = inv["layout"]

    def right(x, y, text, font="Helvetica", size=10):
        c.setFont(font, size); c.drawRightString(x, y, text)

    if lay == 0:      # classic: vendor left, meta right
        c.setFont("Helvetica-Bold", 20); c.drawString(40, H - 60, inv["vendor"])
        c.setFont("Helvetica", 9); c.drawString(40, H - 76, "14 Market Road, Pune 411001 | GSTIN 27AAAPA1234A1Z5")
        c.setFont("Helvetica-Bold", 14); right(W - 40, H - 58, "TAX INVOICE", "Helvetica-Bold", 14)
        right(W - 40, H - 78, f"{L['inv']}: {inv['invoice_number']}")
        right(W - 40, H - 92, f"{L['date']}: {date_txt}")
        c.setFont("Helvetica", 10); c.drawString(40, H - 120, "Bill to:"); c.drawString(40, H - 134, inv["customer"])
        y = H - 175
    elif lay == 1:    # modern: centred header, meta in two columns
        c.setFont("Helvetica-Bold", 22); c.drawCentredString(W / 2, H - 60, inv["vendor"])
        c.setFont("Helvetica", 10); c.drawCentredString(W / 2, H - 78, "INVOICE")
        c.drawString(60, H - 110, f"{L['inv']}"); c.drawString(60, H - 124, inv["invoice_number"])
        c.drawString(300, H - 110, f"{L['date']}"); c.drawString(300, H - 124, date_txt)
        c.drawString(60, H - 150, f"Customer: {inv['customer']}")
        y = H - 190
    elif lay == 2:    # receipt-like, monospaced
        c.setFont("Courier-Bold", 16); c.drawCentredString(W / 2, H - 60, inv["vendor"].upper())
        c.setFont("Courier", 10)
        c.drawString(150, H - 85, f"{L['inv']}: {inv['invoice_number']}")
        c.drawString(150, H - 99, f"{L['date']}: {date_txt}")
        c.drawString(150, H - 113, f"Customer: {inv['customer']}")
        y = H - 150
    else:             # meta placed above the table, vendor in a banner
        c.setFillGray(0.9); c.rect(0, H - 90, W, 90, fill=1, stroke=0); c.setFillGray(0)
        c.setFont("Helvetica-Bold", 18); c.drawString(40, H - 55, inv["vendor"])
        c.setFont("Helvetica", 10); right(W - 40, H - 45, f"{L['inv']}: {inv['invoice_number']}")
        right(W - 40, H - 60, f"{L['date']}: {date_txt}")
        c.drawString(40, H - 115, f"Billed to: {inv['customer']}")
        y = H - 150

    font = "Courier" if lay == 2 else "Helvetica"
    bold = "Courier-Bold" if lay == 2 else "Helvetica-Bold"
    c.setFont(bold, 10)
    c.drawString(40, y, "Description"); right(340, y, "Qty", bold); right(430, y, "Rate", bold); right(W - 40, y, "Amount", bold)
    c.line(40, y - 4, W - 40, y - 4)
    y -= 20
    c.setFont(font, 10)
    for it in inv["items"]:
        c.drawString(40, y, it["description"]); right(340, y, str(it["quantity"]), font)
        right(430, y, money(it["unit_price"], inv["style"]), font); right(W - 40, y, money(it["amount"], inv["style"]), font)
        y -= 16
    c.line(40, y + 6, W - 40, y + 6)
    y -= 14

    def row(label, value, f=font):
        nonlocal y
        c.setFont(f, 10); c.drawString(330, y, label); right(W - 40, y, m(value), f); y -= 16

    row(L["sub"], inv["subtotal"])
    if inv["discount"]: row(L["disc"], inv["discount"])
    row(L["tax"], inv["tax"])
    if inv["other"]: row(L["other"], inv["other"])
    c.line(330, y + 10, W - 40, y + 10)
    row(L["total"], inv["printed_total"], bold)
    c.setFont(font, 8); c.drawString(40, 50, "Thank you for your business. Payment due within 30 days. This is a computer generated invoice.")
    c.save()


# ------------------------------------------------------------------ scan simulation
def to_scan(pdf_path: Path, rng: random.Random, out_base: Path, kind: str) -> tuple[Path, str]:
    src = pymupdf.open(pdf_path)
    img = Image.open(io.BytesIO(src[0].get_pixmap(dpi=150).tobytes("png"))).convert("L")
    src.close()
    angle = rng.choice([-1, 1]) * rng.uniform(1.2, 3.5)
    img = img.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=250)
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.6, 1.1)))
    arr = np.asarray(img, dtype=np.float32) + np.random.default_rng(rng.randint(0, 10**6)).normal(0, 5, (img.height, img.width))
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.8, 0.95))
    if kind == "scan_jpg":
        out = out_base.with_suffix(".jpg"); img.save(out, quality=rng.randint(60, 80))
    elif kind == "scan_png":
        out = out_base.with_suffix(".png"); img.save(out)
    else:                                  # image-only PDF: no text layer at all
        out = out_base.with_suffix(".pdf")
        doc = pymupdf.open(); p = doc.new_page(width=img.width, height=img.height)
        buf = io.BytesIO(); img.save(buf, format="JPEG", quality=75)
        p.insert_image(p.rect, stream=buf.getvalue()); doc.save(out); doc.close()
    return out, kind


# ------------------------------------------------------------------ main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).parent / "data"))
    ap.add_argument("--digital", type=int, default=70)
    ap.add_argument("--scans", type=int, default=30)
    ap.add_argument("--wrong", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    rng = random.Random(a.seed)
    today = date.today()
    out = Path(a.out); inv_dir = out / "invoices"
    inv_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out / "_tmp"; tmp_dir.mkdir(exist_ok=True)
    for old in list(inv_dir.glob("*")) + list(tmp_dir.glob("*")):
        old.unlink()

    total_n = a.digital + a.scans
    kinds = ["digital"] * a.digital + (
        ["scan_jpg"] * (a.scans // 2) + ["scan_png"] * (a.scans // 4)
        + ["scan_pdf"] * (a.scans - a.scans // 2 - a.scans // 4))
    rng.shuffle(kinds)
    # spread the wrong totals proportionally over digital and scan files
    wrong_idx = set(rng.sample(range(total_n), a.wrong))

    rows = []
    for i, kind in enumerate(kinds, 1):
        inv = make_invoice(rng, today)
        if (i - 1) in wrong_idx:
            break_total(rng, inv)
        base = inv_dir / f"invoice_{i:03d}"
        if kind == "digital":
            pdf = base.with_suffix(".pdf")
            draw_pdf(inv, pdf)
        else:                                  # draw to a temp file, then "scan" it
            src = tmp_dir / f"src_{i:03d}.pdf"
            draw_pdf(inv, src)
            pdf, _ = to_scan(src, rng, base, kind)
            src.unlink()
        rows.append({
            "file": pdf.name, "kind": kind, "vendor": inv["vendor"], "invoice_number": inv["invoice_number"],
            "invoice_date": inv["date"].isoformat(), "subtotal": inv["subtotal"], "discount": inv["discount"],
            "tax": inv["tax"], "other_charges": inv["other"], "total": inv["printed_total"],
            "true_total": inv["total"], "wrong_total": inv["wrong_total"], "n_lines": len(inv["items"]),
            "line_items": json.dumps(inv["items"]),
        })

    tmp_dir.rmdir()
    with open(out / "labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    by = {k: sum(r["kind"] == k for r in rows) for k in dict.fromkeys(kinds)}
    print(f"Wrote {len(rows)} files to {inv_dir}")
    print("  by kind:", by, "| wrong totals:", sum(r["wrong_total"] for r in rows))
    print(f"  answer key: {out / 'labels.csv'}")


if __name__ == "__main__":
    main()
