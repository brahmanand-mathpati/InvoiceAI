"""Look-and-feel helpers for the "Harbour" design (see DESIGN.md).

Colours, fonts and radii live in .streamlit/config.toml. The CSS below is kept small: it only does
what a theme cannot (monospace tabular amounts, a plain dashed drop zone, amber warning text).
Anything that comes from an invoice is HTML-escaped before it is shown.
"""
from __future__ import annotations

from html import escape

import streamlit as st

from .money import indian

CSS = """
<style>
:root { --text:#14232A; --muted:#52646B; --rule:#D3E0E4; --warm:#EDF3F5; --action:#0C5B6D; --tint:#E3F0F3; --amber:#9A5B00; --red:#A4322B; }
.num { font-family: 'IBM Plex Mono', ui-monospace, monospace; font-variant-numeric: tabular-nums; text-align: right; }
.iai-title { font-size: 20px; font-weight: 600; margin: 0; }
.iai-sub { color: var(--muted); font-size: 13px; margin: .1rem 0 .8rem; }
.iai-demo { color: var(--amber); border: 1px solid #E5D2B0; background: #FBF6EC; border-radius: 6px; padding: .35rem .7rem; font-size: 13px; margin-bottom: .8rem; }
.iai-counts { color: var(--muted); font-size: 13px; margin: 0 0 .6rem; }
.iai-counts b { color: var(--text); font-weight: 600; }
.iai-empty { border: 1px solid var(--rule); border-radius: 6px; padding: 1rem 1.1rem; color: var(--muted); font-size: 14px; }
.iai-empty b { color: var(--text); display: block; margin-bottom: .15rem; }
.iai-flag { color: var(--amber); font-size: 13px; margin: .15rem 0 .5rem; }
.iai-flag ul { margin: .1rem 0 0; padding-left: 1.1rem; }
.iai-ok { color: var(--action); font-size: 13px; margin: .15rem 0 .5rem; }
.iai-status { font-size: 13px; font-weight: 500; color: var(--c); }
.iai-files { width: 100%; border-collapse: collapse; font-size: 13.5px; margin: .25rem 0 .75rem; }
.iai-files th { text-align: left; font-weight: 500; color: var(--muted); font-size: 12px; padding: .35rem .5rem; border-bottom: 1px solid var(--text); }
.iai-files td { padding: .45rem .5rem; border-bottom: 1px solid var(--rule); vertical-align: top; }
.iai-files td.note { color: var(--muted); font-size: 12.5px; }
.iai-files td.sec { text-align: right; font-family: "IBM Plex Mono", monospace; color: var(--muted); white-space: nowrap; }
.iai-files .busy { color: var(--muted); }
.iai-heading { font-size: 13px; font-weight: 600; margin: 1rem 0 .1rem; }
.st-key-doc, .st-key-docgen { background: var(--warm); border: 1px solid var(--rule); border-radius: 6px; padding: 1rem; }
.st-key-doc img, .st-key-docgen img { border: 1px solid var(--rule); }
[class*="subtotal"] input, [class*="discount"] input, [class*="tax"] input, [class*="other_charges"] input, [class*="total"] input
  { font-family: 'IBM Plex Mono', ui-monospace, monospace; font-variant-numeric: tabular-nums; text-align: right; }
[class*="invoice_date"] input { font-family: 'IBM Plex Mono', ui-monospace, monospace; }
[data-testid^="stBaseButton"] { padding: .3rem .5rem; }
[data-testid^="stBaseButton"] p { white-space: nowrap; }
.iai-why { color: var(--amber); font-size: 12.5px; line-height: 1.35; margin: -.55rem 0 .7rem; }
.iai-queue-head { font-size: 13px; color: var(--muted); margin: .2rem 0 .3rem; }
[data-testid="stFileUploaderDropzone"] { border: 1px dashed #8FB0B8 !important; background: #fff !important; padding: 2rem 1rem !important;
  transition: border-color .15s, background-color .15s; }
[data-testid="stFileUploaderDropzone"]:hover { border: 1px solid var(--action) !important; background: var(--tint) !important; }

[data-testid="stSidebar"] code { color: #E8F3F5 !important; background: #11505F !important; }
/* Motion. Short, runs once, and only where it tells you something changed. */
@keyframes iai-rise { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
@keyframes iai-pop  { from { opacity: 0; transform: scale(.97); } to { opacity: 1; transform: none; } }
@keyframes iai-drop { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
[role="tabpanel"] { animation: iai-rise .26s ease-out; }
[role="dialog"] { animation: iai-pop .2s ease-out; }
.iai-why, .iai-flag, .iai-ok, .iai-empty { animation: iai-drop .22s ease-out; }
.iai-files.settle tbody tr { animation: iai-rise .3s ease-out both; }
.iai-files.settle tbody tr:nth-child(2) { animation-delay: .04s; } .iai-files.settle tbody tr:nth-child(3) { animation-delay: .08s; }
.iai-files.settle tbody tr:nth-child(4) { animation-delay: .12s; } .iai-files.settle tbody tr:nth-child(5) { animation-delay: .16s; }
.iai-files.settle tbody tr:nth-child(n+6) { animation-delay: .2s; }
.iai-files tbody tr { transition: background-color .12s; } .iai-files tbody tr:hover { background: var(--tint); }
[data-testid^="stBaseButton"], [data-testid="stDownloadButton"] button { transition: background-color .15s, border-color .15s, transform .1s; }
[data-testid^="stBaseButton"]:active, [data-testid="stDownloadButton"] button:active { transform: scale(.98); }
.st-key-doc img, .st-key-docgen img { transition: opacity .2s; }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
</style>
"""

# Per-file status while a batch runs, then the final result.
LIVE = {"Waiting": "#52646B", "Reading": "#0C5B6D", "Extracting": "#0C5B6D"}
STATUS = {"ready": ("Checked", "#1B7A4B"), "approved": ("Approved", "#0C5B6D"),
          "needs_review": ("Needs review", "#9A5B00"), "failed": ("Unreadable", "#A4322B")}


def inject_css() -> None:
    st.html(CSS)


def banner(active: int = 0) -> None:
    st.html('<p class="iai-title">InvoiceAI</p>'
            '<p class="iai-sub">Invoice and receipt data, ready for Excel.</p>')


def demo_notice() -> None:
    st.html('<div class="iai-demo"><b>Demo only, do not upload real invoices.</b> '
            "Files are sent to Google's Gemini API to be read.</div>")


def format_inr(value: float) -> str:
    """Indian digit grouping with the rupee sign: ₹12,34,567.50"""
    text = indian(value)
    return f"-₹{text[1:]}" if text.startswith("-") else f"₹{text}"


def summary_cards(records: list[dict]) -> None:
    """One quiet line of counts (name kept so app.py keeps working until the later steps)."""
    if not records:
        return
    ready = sum(r["status"] in ("ready", "approved") for r in records)
    review = sum(r["status"] == "needs_review" for r in records)
    failed = sum(r["status"] == "failed" for r in records)
    inr = sum((r["data"].get("total") or 0.0) for r in records
              if r["status"] != "failed" and (r["data"].get("currency") or "INR").upper() == "INR")
    st.html(f'<p class="iai-counts"><b>{len(records)}</b> files &nbsp;·&nbsp; <b>{ready}</b> checked &nbsp;·&nbsp; '
            f'<b>{review}</b> need review &nbsp;·&nbsp; <b>{failed}</b> unreadable &nbsp;·&nbsp; '
            f'total <b class="num">{escape(format_inr(inr))}</b></p>')


def empty_state(icon: str, title: str, text: str) -> None:
    st.html(f'<div class="iai-empty"><b>{escape(title)}</b>{escape(text)}</div>')


def stamp(status: str) -> None:
    label, color = STATUS[status]
    st.html(f'<span class="iai-status" style="--c:{color}">{escape(label)}</span>')


def reasons_html(reasons: list[str]) -> None:
    if not reasons:
        st.html('<div class="iai-ok">All checks passed.</div>')
        return
    items = "".join(f"<li>{escape(r)}</li>" for r in reasons)
    st.html(f'<div class="iai-flag">Flagged:<ul>{items}</ul></div>')


def field_reasons(reasons: list[str] | None) -> None:
    """Amber one-line reasons directly under a field. Nothing is drawn when the field is fine."""
    if reasons:
        st.html("".join(f'<div class="iai-why">{escape(r)}</div>' for r in reasons))


def html_note(text: str) -> None:
    st.html(f'<div class="iai-queue-head">{escape(text)}</div>')


def file_list(rows: list[tuple[str, str, str, str, str]], settle: bool = False) -> str:
    """HTML table of files. Each row: (file name, status label, colour, note, seconds text)."""
    body = "".join(
        f'<tr><td>{escape(n)}</td><td><span class="iai-status" style="--c:{c}">{escape(lab)}</span></td>'
        f'<td class="note">{escape(note)}</td><td class="sec">{escape(sec)}</td></tr>'
        for n, lab, c, note, sec in rows)
    return (f'<table class="iai-files{" settle" if settle else ""}"><thead><tr><th>File</th><th>Status</th><th>Note</th><th></th></tr></thead>'
            f"<tbody>{body}</tbody></table>")


def live_rows(names: list[str], stages: list[str], results: list[dict | None]) -> str:
    rows = []
    for name, stage, rec in zip(names, stages, results):
        if rec is None:
            rows.append((name, stage, LIVE.get(stage, "#52646B"), "", ""))
        else:
            rows.append(_final_row(rec))
    return file_list(rows)


def _final_row(rec: dict) -> tuple[str, str, str, str, str]:
    label, color = STATUS[rec["status"]]
    note = (rec.get("reasons") or [""])[0]
    if len(rec.get("reasons") or []) > 1:
        note += f" (+{len(rec['reasons']) - 1} more)"
    sec = f"{rec['seconds']:.1f} s" if rec.get("seconds") else ""
    return (rec["filename"], label, color, note, sec)


def batch_table(recs: list[dict]) -> str:
    return file_list([_final_row(r) for r in recs], settle=True)
