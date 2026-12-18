"""Find a value on the invoice page and draw a box around it (Pillow).

Word positions come from:
  * Tesseract (pytesseract.image_to_data) for scans and photos. The page is first straightened by
    the same code that reads it, and the straightened page is what the user sees, so boxes line up.
  * The text layer inside digital PDFs (exact positions, no OCR needed).
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date

import pymupdf as fitz
import pytesseract
from PIL import Image, ImageDraw

from . import reader
from .checks import _norm, date_in_text, parse_date

PREVIEW_DPI = 150
AMBER = (154, 91, 0)           # #9A5B00, the one warning colour
FIELD_LABELS = {
    "vendor": "Vendor", "invoice_number": "Invoice no.", "invoice_date": "Date",
    "subtotal": "Subtotal", "discount": "Discount", "tax": "Tax",
    "other_charges": "Other charges", "total": "Total",
}
MONEY = ("subtotal", "discount", "tax", "other_charges", "total")
# Words that tell us which printed line an amount belongs to.
LINE_HINTS = {
    "subtotal": ("subtotal", "sub total", "taxable", "net amount"),
    "discount": ("discount", "less"),
    "tax": ("gst", "tax", "vat", "cgst", "sgst", "igst"),
    "other_charges": ("shipping", "freight", "delivery", "handling", "packing", "other", "charges"),
    "total": ("total", "grand", "amount due", "payable", "net payable"),
}


@dataclass
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    line: int = 0            # words on the same printed line share this number


@dataclass
class Page:
    image: Image.Image
    words: list[Word] = field(default_factory=list)
    source: str = "none"     # "pdf-text", "tesseract", "drawn" or "none" (no word positions)


# --------------------------------------------------------------------------
# 1. Pages and word positions
# --------------------------------------------------------------------------
def _tesseract_words(img: Image.Image) -> list[Word]:
    d = pytesseract.image_to_data(img, lang="eng", config="--psm 6", output_type=pytesseract.Output.DICT)
    words: list[Word] = []
    line_ids: dict[tuple, int] = {}
    for i, text in enumerate(d["text"]):
        if not text.strip() or float(d["conf"][i]) < 0:
            continue
        key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
        lid = line_ids.setdefault(key, len(line_ids))
        x, y, w, h = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
        words.append(Word(text, x, y, x + w, y + h, lid))
    return words


def load_pages(data: bytes, filename: str, max_pages: int = 3) -> list[Page]:
    """Pages as images plus word positions. Returns [] if the file cannot be opened."""
    ext = reader._ext(filename)
    pages: list[Page] = []
    try:
        if ext == ".pdf":
            doc = fitz.open(stream=data, filetype="pdf")
            for i in range(min(doc.page_count, max_pages)):
                page = doc[i]
                if len(page.get_text("text").strip()) >= reader.MIN_DIGITAL_CHARS:
                    pix = page.get_pixmap(dpi=PREVIEW_DPI)
                    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                    k = PREVIEW_DPI / 72
                    words = [Word(w[4], w[0] * k, w[1] * k, w[2] * k, w[3] * k, w[5] * 1000 + w[6])
                             for w in page.get_text("words")]
                    pages.append(Page(img, words, "pdf-text"))
                else:                                           # a scanned page inside a PDF
                    pix = page.get_pixmap(dpi=reader.OCR_DPI)
                    pages.append(_scan_page(Image.open(io.BytesIO(pix.tobytes("png")))))
        else:
            pages.append(_scan_page(Image.open(io.BytesIO(data))))
    except Exception:
        return []
    return pages


def _scan_page(img: Image.Image) -> Page:
    if not reader.tesseract_available():
        return Page(img.convert("RGB"), [], "none")
    prepared, _ = reader.prepare_for_ocr(img)                  # straightened, greyscale
    return Page(prepared.convert("RGB"), _tesseract_words(prepared), "tesseract")


# --------------------------------------------------------------------------
# 2. Finding a value among the words
# --------------------------------------------------------------------------
Box = tuple[float, float, float, float]


def _union(ws: list[Word]) -> Box:
    return (min(w.x0 for w in ws), min(w.y0 for w in ws), max(w.x1 for w in ws), max(w.y1 for w in ws))


def _line_text(words: list[Word], line: int) -> str:
    return " ".join(w.text for w in words if w.line == line).lower()


def _as_number(token: str) -> float | None:
    t = re.sub(r"[^\d.,]", "", token).strip(".,")
    if not t or not re.search(r"\d", t):
        return None
    for cand in (t.replace(",", ""), t.replace(".", "").replace(",", ".")):   # 1,234.50 or 1.234,50
        try:
            return float(cand)
        except ValueError:
            continue
    return None


def _find_money(words: list[Word], field_name: str, value: float) -> list[Box]:
    hits = []
    for w in words:
        n = _as_number(w.text)
        if n is not None and abs(n - abs(value)) < 0.005:
            hits.append(w)
    if not hits:
        return []
    hints = LINE_HINTS.get(field_name, ())
    on_label = []
    for w in hits:
        line = _line_text(words, w.line)
        if any(h in line for h in hints) and not (field_name == "total" and "sub" in line):
            on_label.append(w)
    chosen = on_label or hits
    return [_union([chosen[-1]])]                                # the last one is usually the summary line


def _find_text(words: list[Word], value: str, max_words: int = 8) -> list[Box]:
    target = _norm(value)
    if not target:
        return []
    by_line: dict[int, list[Word]] = {}
    for w in words:
        by_line.setdefault(w.line, []).append(w)
    best: tuple[int, list[Word]] | None = None
    for line_words in by_line.values():
        line_words.sort(key=lambda w: w.x0)
        for i in range(len(line_words)):
            joined = ""
            for j in range(i, min(i + max_words, len(line_words))):
                joined += _norm(line_words[j].text)
                if joined == target:
                    return [_union(line_words[i:j + 1])]
                if target in joined and (best is None or len(joined) < best[0]):
                    best = (len(joined), line_words[i:j + 1])
                if len(joined) > len(target) + 8:
                    break
    return [_union(best[1])] if best else []


def _find_date(words: list[Word], iso: str) -> list[Box]:
    d = parse_date(iso)
    if d is None:
        return []
    by_line: dict[int, list[Word]] = {}
    for w in words:
        by_line.setdefault(w.line, []).append(w)
    for size in (1, 2, 3, 4):                                    # smallest matching group of words wins
        for line_words in by_line.values():
            line_words.sort(key=lambda w: w.x0)
            for i in range(len(line_words) - size + 1):
                group = line_words[i:i + size]
                if date_in_text(d, " ".join(w.text for w in group)):
                    return [_union(group)]
    return []


def find_boxes(words: list[Word], field_name: str, value) -> list[Box]:
    """Boxes (pixels) around `value` for this field, or [] if it is not on this page."""
    if value in (None, "") or not words:
        return []
    if field_name in MONEY:
        return _find_money(words, field_name, float(value))
    if field_name == "invoice_date":
        return _find_date(words, str(value))
    return _find_text(words, str(value))


# --------------------------------------------------------------------------
# 3. Drawing
# --------------------------------------------------------------------------
def draw_boxes(img: Image.Image, boxes: list[Box]) -> Image.Image:
    """A thin amber outline with a very light amber fill. No text is drawn on the page."""
    base = img.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    pad, width = 4, max(2, base.width // 400)
    for x0, y0, x1, y1 in boxes:
        d.rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), fill=AMBER + (40,), outline=AMBER + (255,), width=width)
    return Image.alpha_composite(base, overlay).convert("RGB")


def annotate(pages: list[Page], flagged: dict[str, object]) -> tuple[list[bytes], list[str], list[str]]:
    """Draw a box for every flagged field we can find.

    flagged: field name -> extracted value (only the fields that have a flag reason).
    Returns (page PNGs, labels of fields boxed, labels of fields that could not be found).
    """
    found: set[str] = set()
    out: list[bytes] = []
    for page in pages:
        boxes: list[Box] = []
        for name, value in flagged.items():
            for b in find_boxes(page.words, name, value):
                boxes.append(b)
                found.add(name)
        img = draw_boxes(page.image, boxes) if boxes else page.image
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        out.append(buf.getvalue())
    located = [FIELD_LABELS[n] for n in flagged if n in found]
    missing = [FIELD_LABELS[n] for n in flagged if n not in found]
    return out, located, missing
