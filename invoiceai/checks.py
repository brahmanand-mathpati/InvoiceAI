"""Rules that decide whether an invoice needs a human to look at it.

Each rule that fails adds one plain-English reason. No reasons => "ready".
The model can be wrong in ways that look perfectly valid, so these checks are
the safety net that stops silent errors.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from .money import indian as inr
from .schema import InvoiceData

# Money values may differ by up to this much (rounding on printed invoices).
MONEY_TOLERANCE = 1.0
# An invoice dated further back than this, or in the future, looks wrong.
MAX_AGE_DAYS = 5 * 365
FUTURE_GRACE_DAYS = 2
POOR_SCAN_CONF = 60.0

REQUIRED_FIELDS = {
    "vendor": "Vendor",
    "invoice_number": "Invoice number",
    "invoice_date": "Date",
    "total": "Total",
}


@dataclass
class CheckResult:
    reasons: list[str] = field(default_factory=list)
    # The same reasons, grouped by the field they belong to: vendor, invoice_number, invoice_date,
    # subtotal, discount, tax, other_charges, total, lines, file.
    fields: dict[str, list[str]] = field(default_factory=dict)

    def add(self, where: str, message: str) -> None:
        self.reasons.append(message)
        self.fields.setdefault(where, []).append(message)

    @property
    def flagged(self) -> bool:
        return bool(self.reasons)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _norm(s: str) -> str:
    """Lower-case and keep only letters/digits so spacing and punctuation never matter."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def number_in_text(value: float, text: str) -> bool:
    """Is this amount printed somewhere in the document text?

    Handles 1,234.50 / 1234.50 / 1.234,50 / 1,234 / 1234 and lakh grouping
    (1,23,456.00) by comparing the digits only.
    """
    target_dec = f"{abs(value):.2f}"                 # "1234.50"
    target_int = target_dec.split(".")[0]            # "1234"
    for m in re.finditer(r"\d[\d,.\s]*\d|\d", text):
        token = m.group(0)
        digits = re.sub(r"[,\s]", "", token)
        # Case 1: "1234.50" or "1,234.50"  -> comma = thousands, dot = decimal.
        if re.fullmatch(r"\d+(\.\d{1,2})?", digits):
            try:
                if abs(float(digits) - abs(value)) < 0.005:
                    return True
            except ValueError:
                pass
        # Case 2: European "1.234,50": dots thousands, comma decimal.
        eu = token.replace(".", "").replace(",", ".").replace(" ", "")
        if re.fullmatch(r"\d+(\.\d{1,2})?", eu):
            try:
                if abs(float(eu) - abs(value)) < 0.005:
                    return True
            except ValueError:
                pass
    # Whole numbers are sometimes printed without decimals.
    if target_dec.endswith(".00") and re.search(rf"(?<![\d.]){target_int}(?![\d])", text.replace(",", "")):
        return True
    return False


def _printed(name: str, value: float, text: str) -> bool:
    """Is this amount printed in the text? Total tax may be printed as two halves (CGST + SGST)."""
    if number_in_text(value, text):
        return True
    if name == "tax":
        half = round(value / 2, 2)
        return number_in_text(half, text) and number_in_text(round(value - half, 2), text)
    return False


def text_contains(needle: str, text: str) -> bool:
    n = _norm(needle)
    return bool(n) and n in _norm(text)


_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def date_in_text(d: date, text: str) -> bool:
    """Is the date printed in any common format in the text?"""
    low = text.lower()
    day, month, year = d.day, d.month, d.year
    mon = _MONTHS[month - 1]
    patterns = [
        rf"\b0?{day}[\s\-/.,]*{mon}[a-z]*[\s\-/.,]*(?:{year}|{year % 100:02d})\b",   # 05 Mar 2026
        rf"\b{mon}[a-z]*[\s\-/.,]*0?{day}(?:st|nd|rd|th)?[\s\-/.,]*(?:{year}|{year % 100:02d})\b",  # Mar 5, 2026
        rf"\b0?{day}[\-/. ]0?{month}[\-/. ](?:{year}|{year % 100:02d})\b",           # 05/03/2026
        rf"\b0?{month}[\-/. ]0?{day}[\-/. ](?:{year}|{year % 100:02d})\b",           # 03/05/2026
        rf"\b{year}[\-/. ]0?{month}[\-/. ]0?{day}\b",                                # 2026-03-05
    ]
    return any(re.search(p, low) for p in patterns)


# --------------------------------------------------------------------------
# main entry point
# --------------------------------------------------------------------------
def run_checks(
    data: InvoiceData,
    text: str,
    ocr_confidence: float | None = None,
    today: date | None = None,
) -> CheckResult:
    today = today or date.today()
    res = CheckResult()

    # 1. Key fields present
    for attr, label in REQUIRED_FIELDS.items():
        v = getattr(data, attr)
        if v is None or (isinstance(v, str) and not v.strip()):
            res.add(attr, f"{label} is missing.")

    # 2. Poor scan
    if ocr_confidence is not None and ocr_confidence < POOR_SCAN_CONF:
        res.add("file", f"Poor scan quality (OCR confidence {ocr_confidence:.0f}%). Values may be misread.")
    if len(text.strip()) < 40:
        res.add("file", "Almost no text could be read from this file.")

    # 3. Totals must add up: subtotal - discount + tax + other = total
    if data.subtotal is not None and data.total is not None:
        disc, tax, other = data.discount or 0, data.tax or 0, data.other_charges or 0
        expected = data.subtotal - disc + tax + other
        if abs(expected - data.total) > MONEY_TOLERANCE:
            expr = inr(data.subtotal)
            if disc:
                expr += f" - {inr(disc)}"
            if tax:
                expr += f" + {inr(tax)}"
            if other:
                expr += f" + {inr(other)}"
            diff = data.total - expected
            res.add("total", f"Totals do not add up: {expr} = {inr(expected)}. "
                             f"Extracted total is {inr(abs(diff))} {'higher' if diff > 0 else 'lower'}.")
    elif data.total is not None and data.subtotal is None:
        res.add("subtotal", "Subtotal is missing, so the total cannot be verified.")

    # 4. Line items must add up (to the subtotal)
    if data.line_items:
        amounts = [li.amount for li in data.line_items]
        if any(a is None for a in amounts):
            res.add("lines", "Some line items have no amount.")
        else:
            line_sum = sum(amounts)  # type: ignore[arg-type]
            if data.subtotal is not None and abs(line_sum - data.subtotal) > MONEY_TOLERANCE:
                res.add("subtotal", f"Line items add up to {inr(line_sum)} but the subtotal is {inr(data.subtotal)}.")
        for i, li in enumerate(data.line_items, 1):
            if None not in (li.quantity, li.unit_price, li.amount):
                if abs(li.quantity * li.unit_price - li.amount) > MONEY_TOLERANCE:  # type: ignore[operator]
                    res.add("lines", f"Line {i}: quantity x price ({inr(li.quantity * li.unit_price)}) "  # type: ignore[operator]
                                     f"does not match amount ({inr(li.amount)}).")
    elif data.total is not None:
        res.add("lines", "No line items were found.")

    # 5. Date looks sensible
    raw_date = data.invoice_date
    if raw_date:
        d = parse_date(raw_date)
        if d is None:
            res.add("invoice_date", f"Date '{raw_date}' is not a valid YYYY-MM-DD date.")
        elif (d - today).days > FUTURE_GRACE_DAYS:
            res.add("invoice_date", f"Date {raw_date} is in the future.")
        elif (today - d).days > MAX_AGE_DAYS:
            res.add("invoice_date", f"Date {raw_date} is more than 5 years old.")

    # 6. Every extracted value must be found in the document text.
    if text.strip():
        if data.vendor and not text_contains(data.vendor, text):
            res.add("vendor", f"Vendor '{data.vendor}' was not found in the document text.")
        if data.invoice_number and not text_contains(data.invoice_number, text):
            res.add("invoice_number", f"Invoice number '{data.invoice_number}' was not found in the document text.")
        d = parse_date(data.invoice_date)
        if d and not date_in_text(d, text):
            res.add("invoice_date", f"Date {data.invoice_date} was not found in the document text.")
        for name in ("subtotal", "discount", "tax", "other_charges", "total"):
            v = getattr(data, name)
            if v is not None and v != 0 and not _printed(name, v, text):
                res.add(name, f"{name.replace('_', ' ').capitalize()} {inr(v)} was not found in the document text.")

    return res
