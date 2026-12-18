"""Export reviewed invoices to Excel / CSV.

Two tables are produced:
  * Invoices    - one row per invoice (you choose the column order)
  * Line items  - one row per line item, still carrying the original file name

Formula injection: a text cell that starts with = + - @ (or a tab / carriage
return) is run as a formula by Excel. A hostile invoice could contain a vendor
name like  =HYPERLINK("http://evil","click")  . We neutralise that by putting a
single quote in front, which is the standard defence (OWASP "CSV Injection").
"""
from __future__ import annotations

import io
import json
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# Column id -> friendly header. The user picks which to include and in what order.
COLUMN_LABELS: dict[str, str] = {
    "source_file": "Original file name",
    "vendor": "Vendor",
    "invoice_number": "Invoice number",
    "invoice_date": "Invoice date",
    "currency": "Currency",
    "subtotal": "Subtotal",
    "discount": "Discount",
    "tax": "Tax",
    "other_charges": "Other charges",
    "total": "Total",
    "status": "Status",
    "flag_reasons": "Flag reasons",
    "line_items": "Line items (summary)",
}
DEFAULT_COLUMNS = list(COLUMN_LABELS)
LINE_COLUMNS = ["source_file", "vendor", "invoice_number", "description", "quantity",
                "unit_price", "amount"]
LINE_LABELS = {
    "source_file": "Original file name", "vendor": "Vendor",
    "invoice_number": "Invoice number", "description": "Description",
    "quantity": "Quantity", "unit_price": "Unit price", "amount": "Amount",
}

_DANGEROUS_START = ("=", "+", "-", "@", "\t", "\r", "\n")


def safe_cell(value: Any) -> Any:
    """Return a value that is safe to put in a spreadsheet cell."""
    if isinstance(value, str):
        stripped = value.lstrip()
        if value.startswith(_DANGEROUS_START) or stripped.startswith(_DANGEROUS_START[:4]):
            return "'" + value
    return value


def _records_to_frames(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    inv_rows, line_rows = [], []
    for r in records:
        d = r["data"]
        items = d.get("line_items") or []
        summary = "; ".join(
            f"{(li.get('description') or '?')} x{li.get('quantity') if li.get('quantity') is not None else '?'}"
            f" = {li.get('amount') if li.get('amount') is not None else '?'}"
            for li in items
        )
        inv_rows.append({
            "source_file": r["filename"],
            **{k: d.get(k) for k in ("vendor", "invoice_number", "invoice_date", "currency",
                                     "subtotal", "discount", "tax", "other_charges", "total")},
            "status": r.get("status", ""),
            "flag_reasons": " | ".join(r.get("reasons") or []),
            "line_items": summary,
        })
        for li in items:
            line_rows.append({
                "source_file": r["filename"], "vendor": d.get("vendor"),
                "invoice_number": d.get("invoice_number"),
                "description": li.get("description"), "quantity": li.get("quantity"),
                "unit_price": li.get("unit_price"), "amount": li.get("amount"),
            })
    inv = pd.DataFrame(inv_rows, columns=list(COLUMN_LABELS))
    lines = pd.DataFrame(line_rows, columns=LINE_COLUMNS)
    return inv, lines


def _clean(df: pd.DataFrame, columns: list[str], labels: dict[str, str]) -> pd.DataFrame:
    out = df[[c for c in columns if c in df.columns]].copy()
    out = out.astype(object).where(out.notna(), None)
    out = out.map(safe_cell)
    return out.rename(columns=labels)


def build_tables(records: list[dict], columns: list[str] | None = None):
    columns = columns or DEFAULT_COLUMNS
    inv, lines = _records_to_frames(records)
    return _clean(inv, columns, COLUMN_LABELS), _clean(lines, LINE_COLUMNS, LINE_LABELS)


def to_csv_bytes(records: list[dict], columns: list[str] | None = None, which: str = "invoices") -> bytes:
    inv, lines = build_tables(records, columns)
    df = inv if which == "invoices" else lines
    # utf-8-sig so Excel opens rupee signs and accents correctly.
    return df.to_csv(index=False).encode("utf-8-sig")


def to_excel_bytes(records: list[dict], columns: list[str] | None = None) -> bytes:
    inv, lines = build_tables(records, columns)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xl:
        inv.to_excel(xl, sheet_name="Invoices", index=False)
        lines.to_excel(xl, sheet_name="Line items", index=False)
        for ws in xl.book.worksheets:
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="0C5B6D")
                cell.alignment = Alignment(vertical="center")
            ws.freeze_panes = "A2"
            for idx, col in enumerate(ws.columns, 1):
                width = max((len(str(c.value)) if c.value is not None else 0) for c in col)
                ws.column_dimensions[get_column_letter(idx)].width = min(max(width + 2, 12), 60)
            # Belt and braces: force every text cell to be stored as plain text.
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    if isinstance(c.value, str):
                        c.data_type = "s"
    return buf.getvalue()


def records_to_json(records: list[dict]) -> str:
    return json.dumps(records, ensure_ascii=False, indent=2, default=str)
