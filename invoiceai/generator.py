"""Make a GST invoice: the maths, the amount in words, and the PDF.

Nothing here touches the network. All amounts are in rupees; the PDF uses Indian digit grouping.
"""
from __future__ import annotations

import io
import os
import re
from dataclasses import dataclass, field
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .money import indian

GST_RATES = [0, 5, 12, 18, 28]
LAYOUTS = {
    "ledger": "Ledger: clean, thin rules",
    "banner": "Banner: filled header band",
    "boxed": "Boxed: ruled, traditional GST look",
    "compact": "Compact: denser, for long lists",
}
GSTIN_PATTERN = r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]"


@dataclass
class Party:
    name: str = ""
    address: str = ""
    gstin: str = ""
    contact: str = ""          # phone and/or email


@dataclass
class Item:
    description: str = ""
    hsn: str = ""
    qty: float = 1.0
    rate: float = 0.0
    gst: float = 18.0          # percent


@dataclass
class Invoice:
    number: str = ""
    issued: date = field(default_factory=date.today)
    due: date | None = None
    seller: Party = field(default_factory=Party)
    buyer: Party = field(default_factory=Party)
    items: list[Item] = field(default_factory=list)
    charge_gst: bool = True
    interstate: bool = False   # True: one IGST line. False: CGST + SGST halves.
    discount: float = 0.0      # flat rupees off the subtotal
    other_charges: float = 0.0  # freight etc., not taxed
    notes: str = ""
    bank: str = ""
    logo: bytes | None = None
    layout: str = "ledger"      # one of LAYOUTS
    accent: str = "#0C5B6D"     # colour of the title, header band and total, as #RRGGBB


@dataclass
class Totals:
    subtotal: float = 0.0
    discount: float = 0.0
    taxable: float = 0.0
    tax: float = 0.0
    other: float = 0.0
    round_off: float = 0.0
    grand: float = 0.0
    by_rate: dict[float, tuple[float, float]] = field(default_factory=dict)   # rate -> (taxable, tax)
    lines: list[tuple[float, float, float]] = field(default_factory=list)     # (amount, taxable, tax) per item


# --------------------------------------------------------------------------
# Maths
# --------------------------------------------------------------------------
def compute(inv: Invoice) -> Totals:
    t = Totals()
    amounts = [round(i.qty * i.rate, 2) for i in inv.items]
    t.subtotal = round(sum(amounts), 2)
    t.discount = round(min(max(inv.discount, 0.0), t.subtotal), 2)
    share = (t.discount / t.subtotal) if t.subtotal else 0.0         # discount is spread over every line
    for item, amount in zip(inv.items, amounts):
        taxable = round(amount * (1 - share), 2)
        tax = round(taxable * item.gst / 100, 2) if inv.charge_gst else 0.0
        t.lines.append((amount, taxable, tax))
        t.taxable += taxable
        t.tax += tax
        if inv.charge_gst:
            old = t.by_rate.get(item.gst, (0.0, 0.0))
            t.by_rate[item.gst] = (round(old[0] + taxable, 2), round(old[1] + tax, 2))
    t.taxable, t.tax = round(t.taxable, 2), round(t.tax, 2)
    t.other = round(max(inv.other_charges, 0.0), 2)
    raw = t.taxable + t.tax + t.other
    t.grand = float(round(raw))
    t.round_off = round(t.grand - raw, 2)
    return t


_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
         "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _under_100(n: int) -> str:
    return _ONES[n] if n < 20 else (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else ""))


def _under_1000(n: int) -> str:
    out = []
    if n >= 100:
        out.append(_ONES[n // 100] + " Hundred")
        n %= 100
    if n:
        out.append(_under_100(n))
    return " ".join(out)


def rupees_in_words(amount: float) -> str:
    """Indian system: 2990400 -> 'Rupees Twenty Nine Lakh Ninety Thousand Four Hundred Only'."""
    rupees, paise = int(amount), round((amount - int(amount)) * 100)
    if paise == 100:
        rupees, paise = rupees + 1, 0
    parts = []
    for size, name in ((10_000_000, "Crore"), (100_000, "Lakh"), (1000, "Thousand")):
        n, rupees_left = divmod(rupees, size)
        if n:
            parts.append(f"{_under_100(n) if n < 100 else _under_1000(n)} {name}")
        rupees = rupees_left
    if rupees:
        parts.append(_under_1000(rupees))
    words = " ".join(parts) or "Zero"
    text = f"Rupees {words}"
    if paise:
        text += f" and {_under_100(paise)} Paise"
    return text + " Only"


def problems(inv: Invoice) -> list[str]:
    """Plain-English reasons the invoice cannot be made yet."""
    import re
    out = []
    if not inv.seller.name.strip():
        out.append("Add the name of the business sending the invoice.")
    if not inv.buyer.name.strip():
        out.append("Add the name of the client being billed.")
    if not any(i.description.strip() and i.qty * i.rate > 0 for i in inv.items):
        out.append("Add at least one line with a description, a quantity and a rate.")
    for who, p in (("Your", inv.seller), ("Client", inv.buyer)):
        g = p.gstin.strip().upper()
        if g and not re.fullmatch(GSTIN_PATTERN, g):
            out.append(f"{who} GSTIN {g} does not look right (15 letters and digits, like 27AAPFU0939F1ZV).")
    return out


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------
_FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
]
_fonts: tuple[str, str, str] | None = None


def _pdf_fonts() -> tuple[str, str, str]:
    """(regular, bold, rupee sign). Uses a real font so the rupee sign prints; falls back to 'Rs.'."""
    global _fonts
    if _fonts is None:
        _fonts = ("Helvetica", "Helvetica-Bold", "Rs. ")
        for regular, bold in _FONT_CANDIDATES:
            if os.path.exists(regular) and os.path.exists(bold):
                pdfmetrics.registerFont(TTFont("InvReg", regular))
                pdfmetrics.registerFont(TTFont("InvBold", bold))
                _fonts = ("InvReg", "InvBold", "\u20b9")
                break
    return _fonts


def _fmt_date(d: date | None) -> str:
    return d.strftime("%d %b %Y") if d else ""


def _para(text: str) -> str:
    return escape(text).replace("\n", "<br/>")


def _colour(value: str, fallback: str = "#0C5B6D"):
    try:
        return colors.HexColor(value if re.fullmatch(r"#[0-9A-Fa-f]{6}", value or "") else fallback)
    except Exception:
        return colors.HexColor(fallback)


def build_pdf(inv: Invoice) -> bytes:
    reg, bold, rs = _pdf_fonts()
    t = compute(inv)
    layout = inv.layout if inv.layout in LAYOUTS else "ledger"
    banner, boxed, compact = layout == "banner", layout == "boxed", layout == "compact"
    ink, grey, rule = colors.HexColor("#14232A"), colors.HexColor("#52646B"), colors.HexColor("#D3E0E4")
    accent = _colour(inv.accent)
    mist, white = colors.HexColor("#EDF3F5"), colors.white
    base = 8.5 if compact else 9
    pad = 2 if compact else 4
    s = lambda **kw: ParagraphStyle("x", fontName=kw.pop("font", reg), fontSize=kw.pop("size", base),  # noqa: E731
                                    leading=kw.pop("lead", base + 3.5), textColor=kw.pop("color", ink), **kw)
    small, label, num = s(), s(color=grey, size=8), s(alignment=2)
    money = lambda v: f"{rs}{indian(v)}"  # noqa: E731

    buf = io.BytesIO()
    side = 12 * mm if compact else 16 * mm
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=side, rightMargin=side, topMargin=11 * mm if compact else 14 * mm,
                            bottomMargin=12 * mm, title=f"Invoice {inv.number}")
    width = A4[0] - 2 * side
    story: list = []
    NOPAD = [("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]

    # ---- header
    title = "Tax Invoice" if (inv.charge_gst and inv.seller.gstin.strip()) else "Invoice"
    logo_cell: object = ""
    if inv.logo:
        try:
            iw, ih = ImageReader(io.BytesIO(inv.logo)).getSize()
            k = min(46 * mm / iw, (14 if compact else 20) * mm / ih)
            logo_cell = Image(io.BytesIO(inv.logo), width=iw * k, height=ih * k, hAlign="RIGHT")
        except Exception:
            logo_cell = ""
    facts = [("Invoice no.", inv.number), ("Date", _fmt_date(inv.issued))] + ([("Due date", _fmt_date(inv.due))] if inv.due else [])

    if banner:
        if logo_cell:
            story += [Table([[logo_cell]], colWidths=[width], style=TableStyle([("ALIGN", (0, 0), (-1, -1), "LEFT")] + NOPAD)),
                      Spacer(1, 3 * mm)]
        right = [Paragraph(f"{escape(a)}&nbsp;&nbsp;<b>{_para(b)}</b>", s(color=white, alignment=2)) for a, b in facts]
        band = Table([[Paragraph(title, s(font=bold, size=20, lead=24, color=white)), right]], colWidths=[width * 0.5, width * 0.5])
        band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), accent), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                                  ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
        story += [band, Spacer(1, 5 * mm)]
    elif boxed:
        head = Table([[logo_cell, Paragraph(title.upper(), s(font=bold, size=15, lead=19, alignment=1, color=accent)), ""]],
                     colWidths=[45 * mm, width - 90 * mm, 45 * mm])
        head.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, ink), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                  ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        cells = [[Paragraph(a, label), Paragraph(_para(b), s(font=bold))] for a, b in facts]
        meta = Table([[c[0] for c in cells], [c[1] for c in cells]], colWidths=[width / len(cells)] * len(cells))
        meta.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, ink), ("INNERGRID", (0, 0), (-1, -1), 0.4, ink),
                                  ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        story += [head, meta, Spacer(1, 4 * mm)]
    elif compact:
        line = "&nbsp;&nbsp;·&nbsp;&nbsp;".join(f"{escape(a)} <b>{_para(b)}</b>" for a, b in facts)
        head = Table([[Paragraph(title, s(font=bold, size=14, lead=17, color=accent)), Paragraph(line, s(alignment=2)), logo_cell]],
                     colWidths=[width * 0.2, width * 0.8 - (46 * mm if logo_cell else 0), 46 * mm if logo_cell else 0])
        head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 1.2, accent),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 5)] + NOPAD))
        story += [head, Spacer(1, 3 * mm)]
    else:
        left = [Paragraph(title, s(font=bold, size=20, lead=24, color=accent)), Spacer(1, 2 * mm)]
        meta = [[Paragraph(a, label), Paragraph(_para(b), s(font=bold) if i == 0 else small)] for i, (a, b) in enumerate(facts)]
        meta_t = Table(meta, colWidths=[22 * mm, 55 * mm])
        meta_t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                    ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        left.append(meta_t)
        head = Table([[left, logo_cell]], colWidths=[width - 50 * mm, 50 * mm])
        head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")] + NOPAD))
        story += [head, Spacer(1, 6 * mm)]

    # ---- billed by / to
    def party(title_: str, p: Party):
        rows = [Paragraph(title_, label), Paragraph(_para(p.name), s(font=bold, size=base + 1.5, lead=base + 5))]
        if p.address.strip():
            rows.append(Paragraph(_para(p.address), small))
        if p.gstin.strip():
            rows.append(Paragraph("GSTIN: " + escape(p.gstin.strip().upper()), small))
        if p.contact.strip():
            rows.append(Paragraph(_para(p.contact), small))
        return rows

    parties = Table([[party("Billed by", inv.seller), party("Billed to", inv.buyer)]], colWidths=[width / 2, width / 2])
    pstyle = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]
    if banner:
        pstyle += [("BACKGROUND", (0, 0), (-1, -1), mist), ("LEFTPADDING", (0, 0), (-1, -1), 9)]
    elif boxed:
        pstyle += [("BOX", (0, 0), (-1, -1), 0.8, ink), ("LINEAFTER", (0, 0), (0, 0), 0.4, ink), ("LEFTPADDING", (0, 0), (-1, -1), 7)]
    else:
        pstyle += [("LINEABOVE", (0, 0), (-1, 0), 0.6, rule)] + [("LEFTPADDING", (0, 0), (-1, -1), 0)]
    parties.setStyle(TableStyle(pstyle))
    story += [parties, Spacer(1, 4 * mm if compact else 6 * mm)]

    # ---- line items
    head_row = ["#", "Item", "HSN/SAC", "Qty", "Rate", "Amount"]
    if inv.charge_gst:
        head_row.insert(5, "GST")
    hcol = white if banner else grey
    rows = [[Paragraph(h, s(font=bold, size=8, color=hcol, alignment=0 if i < 3 else 2)) for i, h in enumerate(head_row)]]
    for n, (item, (amount, taxable, tax)) in enumerate(zip(inv.items, t.lines), 1):
        if not item.description.strip() and amount == 0:
            continue
        r = [Paragraph(str(n), small), Paragraph(_para(item.description), small), Paragraph(escape(item.hsn), small),
             Paragraph(f"{item.qty:g}", num), Paragraph(money(item.rate), num)]
        if inv.charge_gst:
            r.append(Paragraph(f"{item.gst:g}%", num))
        r.append(Paragraph(money(amount), num))
        rows.append(r)
    cols = [8 * mm, None, 22 * mm, 14 * mm, 26 * mm, 28 * mm]
    if inv.charge_gst:
        cols.insert(5, 14 * mm)
    cols[1] = width - sum(c for c in cols if c)
    items_t = Table(rows, colWidths=cols, repeatRows=1)
    istyle = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
              ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad)]
    if banner:
        istyle += [("BACKGROUND", (0, 0), (-1, 0), accent), ("LINEBELOW", (0, 1), (-1, -1), 0.4, rule)]
    elif boxed:
        istyle += [("GRID", (0, 0), (-1, -1), 0.5, ink), ("BACKGROUND", (0, 0), (-1, 0), mist)]
    else:
        istyle += [("LINEBELOW", (0, 0), (-1, 0), 0.8, ink), ("LINEBELOW", (0, 1), (-1, -1), 0.4, rule)]
    items_t.setStyle(TableStyle(istyle))
    story += [items_t, Spacer(1, 3 * mm)]

    # ---- totals (right-aligned amounts)
    tot = [["Subtotal", money(t.subtotal)]]
    if t.discount:
        tot.append(["Discount", "- " + money(t.discount)])
    if inv.charge_gst:
        if inv.interstate:
            tot.append(["IGST", money(t.tax)])
        else:
            half = round(t.tax / 2, 2)
            tot += [["CGST", money(half)], ["SGST", money(round(t.tax - half, 2))]]
    if t.other:
        tot.append(["Other charges", money(t.other)])
    if t.round_off:
        tot.append(["Round off", ("- " if t.round_off < 0 else "") + money(abs(t.round_off))])
    body = [[Paragraph(a, small), Paragraph(b, num)] for a, b in tot]
    tcol = white if banner else (accent if boxed else ink)
    body.append([Paragraph("Total", s(font=bold, size=11, lead=14, color=tcol)),
                 Paragraph(money(t.grand), s(font=bold, size=11, lead=14, alignment=2, color=tcol))])
    totals_t = Table(body, colWidths=[32 * mm, 38 * mm], hAlign="RIGHT")
    tstyle = [("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
              ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if banner:
        tstyle += [("BACKGROUND", (0, -1), (-1, -1), accent), ("TOPPADDING", (0, -1), (-1, -1), 5), ("BOTTOMPADDING", (0, -1), (-1, -1), 5)]
    elif boxed:
        tstyle += [("BOX", (0, 0), (-1, -1), 0.8, ink), ("LINEABOVE", (0, -1), (-1, -1), 0.8, ink)]
    else:
        tstyle += [("LINEABOVE", (0, -1), (-1, -1), 0.8, ink)]
    totals_t.setStyle(TableStyle(tstyle))
    story += [totals_t, Spacer(1, 3 * mm),
              Paragraph("<b>Amount in words:</b> " + escape(rupees_in_words(t.grand)), small), Spacer(1, 4 * mm)]

    # ---- GST summary by rate
    if inv.charge_gst and t.by_rate:
        head2 = ["GST rate", "Taxable value"] + (["IGST"] if inv.interstate else ["CGST", "SGST"])
        grid = [[Paragraph(h, s(font=bold, size=8, color=grey, alignment=0 if i == 0 else 2)) for i, h in enumerate(head2)]]
        for rate, (taxable, tax) in sorted(t.by_rate.items()):
            cells = [Paragraph(f"{rate:g}%", small), Paragraph(money(taxable), num)]
            if inv.interstate:
                cells.append(Paragraph(money(tax), num))
            else:
                cells += [Paragraph(money(round(tax / 2, 2)), num), Paragraph(money(round(tax - round(tax / 2, 2), 2)), num)]
            grid.append(cells)
        gt = Table(grid, colWidths=[22 * mm] + [(width * 0.6 - 22 * mm) / (len(head2) - 1)] * (len(head2) - 1), hAlign="LEFT")
        gstyle = [("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        gstyle += ([("GRID", (0, 0), (-1, -1), 0.4, ink), ("BACKGROUND", (0, 0), (-1, 0), mist)] if boxed else
                   [("LINEBELOW", (0, 0), (-1, 0), 0.6, ink), ("LINEBELOW", (0, 1), (-1, -1), 0.3, rule)])
        gt.setStyle(TableStyle(gstyle))
        story += [gt, Spacer(1, 4 * mm)]

    # ---- bank, notes
    blocks = [(h, x) for h, x in (("Payment details", inv.bank), ("Notes and terms", inv.notes)) if x.strip()]
    if boxed and blocks:
        cell = [[[Paragraph(h, label), Paragraph(_para(x), small)] for h, x in blocks]]
        bt = Table(cell, colWidths=[width / len(blocks)] * len(blocks))
        bt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, ink), ("INNERGRID", (0, 0), (-1, -1), 0.4, ink),
                                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 5),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 7)]))
        story.append(bt)
    else:
        for heading, text in blocks:
            story += [Paragraph(heading, label), Paragraph(_para(text), small), Spacer(1, 3 * mm)]

    doc.build(story)
    return buf.getvalue()


def render_pdf_page(pdf: bytes, dpi: int = 110) -> bytes:
    """First page of the PDF as PNG, for the live preview."""
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    return doc[0].get_pixmap(dpi=dpi).tobytes("png")
