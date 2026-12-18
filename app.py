"""InvoiceAI - Streamlit app.  Run locally with:  streamlit run app.py"""
from __future__ import annotations

import hmac
import os
from html import escape
import time

import pandas as pd
import streamlit as st

from invoiceai import create_ui, exporter, highlight, pipeline, reader, samples, ui
from invoiceai.envfile import load_env
from invoiceai.extractor import MODEL, make_client
from invoiceai.money import indian
from invoiceai.schema import InvoiceData

st.set_page_config(
    page_title="InvoiceAI", page_icon=":material/receipt_long:", layout="wide",
    initial_sidebar_state="collapsed",
)
ui.inject_css()

MAX_FILES_PER_BATCH = 100
MAX_FILE_MB = 15
STATUS_LABEL = {"ready": "Ready", "needs_review": "Needs review", "approved": "Approved", "failed": "Failed"}
STATUS_ICON = {"ready": ":material/check_circle:", "needs_review": ":material/flag:",
               "approved": ":material/verified:", "failed": ":material/error:"}


# ----------------------------------------------------------------------------
# Secrets and login
# ----------------------------------------------------------------------------
def secret(name: str) -> str:
    """Read a value from Streamlit secrets, then from .env. Returns '' if it is not set."""
    try:
        value = str(st.secrets.get(name, "") or "")
    except Exception:  # no secrets file at all
        value = ""
    load_env()
    return value or os.environ.get(name, "")


def is_signed_in() -> bool:
    return bool(st.session_state.get("authed"))


def try_sign_in(password: str) -> str | None:
    """Check the password. Returns an error message, or None when it worked. Five wrong tries lock it for 30 s."""
    expected = secret("APP_PASSWORD")
    if not expected:
        return "Sign-in is not set up on this copy of the app (no APP_PASSWORD). You can keep using it as a guest."
    wait_s = st.session_state.get("lock_until", 0) - time.time()
    if wait_s > 0:
        return f"Too many wrong tries. Please wait {int(wait_s) + 1} seconds."
    if hmac.compare_digest(password.encode(), expected.encode()):
        st.session_state.authed = True
        st.session_state.fails = 0
        return None
    st.session_state.fails = st.session_state.get("fails", 0) + 1
    if st.session_state.fails >= 5:
        st.session_state.lock_until = time.time() + 30
        st.session_state.fails = 0
    return "That password is not correct."


@st.dialog("Sign in")
def sign_in_dialog() -> None:
    st.caption("Signing in lets you read your own files with Gemini. Everything else works without it.")
    with st.form("login"):
        pw = st.text_input("Password", type="password")
        go = st.form_submit_button("Sign in", type="primary", width="stretch")
    if go:
        err = try_sign_in(pw)
        if err is None:
            st.rerun()
        st.error(err)


@st.dialog("Welcome to InvoiceAI")
def welcome_dialog() -> None:
    st.html('<div class="iai-demo"><b>Demo only, do not upload real invoices.</b> '
            "Files you read are sent to Google's Gemini API.</div>")
    st.markdown(
        "**As a guest you can**\n"
        "- Load the sample invoices and try the review and export screens\n"
        "- Make a GST invoice PDF in the Create invoice tab\n\n"
        "**After signing in you can also**\n"
        "- Read your own PDFs and photos")
    a, b = st.columns(2)
    if a.button("Continue as guest", width="stretch"):
        st.rerun()
    if b.button("Sign in", type="primary", width="stretch"):
        st.session_state.open_signin = True
        st.rerun()


if st.session_state.pop("open_signin", False):
    sign_in_dialog()
elif not st.session_state.get("welcomed"):
    st.session_state.welcomed = True
    welcome_dialog()

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
st.session_state.setdefault("records", [])
st.session_state.setdefault("files", {})        # record id -> (filename, bytes)
st.session_state.setdefault("seen", set())      # (filename, size) already processed
st.session_state.setdefault("uploader_n", 0)
records: list[dict] = st.session_state.records


@st.cache_resource
def get_client(api_key: str):
    return make_client(api_key)


@st.cache_data(show_spinner="Marking the page...", max_entries=32)
def marked_pages(data: bytes, filename: str, flagged: tuple):
    """Page images with a box around each flagged value. Cached so editing a field does not redo OCR."""
    pages = highlight.load_pages(data, filename)
    return highlight.annotate(pages, dict(flagged)) if pages else ([], [], [])


def flagged_values(rec: dict) -> dict:
    """Flagged fields (those with a reason under them) and the value extracted for each."""
    out = {}
    for name in highlight.FIELD_LABELS:
        if rec.get("fields", {}).get(name):
            v = rec["data"].get(name)
            out[name] = v
    return out


def clear_all() -> None:
    for rid in [r["id"] for r in records]:
        drop_form_state(rid)
    st.session_state.records = []
    st.session_state.files = {}
    st.session_state.seen = set()
    st.session_state.uploader_n += 1


def drop_form_state(rid: str) -> None:
    for k in [k for k in st.session_state if str(k).startswith(f"{rid}:")]:
        del st.session_state[k]


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    st.subheader("InvoiceAI")
    st.caption(f"Model: `{MODEL}`")
    st.caption("API storage is switched off (`store=False`).")
    ocr_ok = reader.tesseract_available()
    st.caption(":material/check_circle: Scan reading (OCR) is ready" if ocr_ok
               else ":material/warning: Tesseract OCR not found: only digital PDFs can be read")
    if st.button("Load sample invoices", icon=":material/science:", width="stretch",
                 help="Six made-up invoices. No API key needed."):
        for s in samples.sample_records():
            records.append(s)
        st.rerun()
    if records and st.button("Clear everything", icon=":material/delete:", width="stretch"):
        clear_all()
        st.rerun()
    st.divider()
    if is_signed_in():
        st.caption("Signed in")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            st.session_state.clear()
            st.rerun()
    else:
        st.caption("Browsing as a guest")
        if st.button("Sign in", icon=":material/login:", width="stretch"):
            st.session_state.open_signin = True
            st.rerun()

# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------
step = 0 if not records else (1 if any(r["status"] in ("needs_review", "failed") for r in records) else 2)
ui.banner(step)
ui.demo_notice()
ui.summary_cards(records)

tab_up, tab_rev, tab_exp, tab_new = st.tabs([":material/upload: Upload", ":material/fact_check: Review",
                                             ":material/download: Export", ":material/edit_document: Create invoice"])

# ----------------------------------------------------------------------------
# TAB 1: Upload
# ----------------------------------------------------------------------------
with tab_up:
    uploads = st.file_uploader(
        "Drop invoices here", type=["pdf", "jpg", "jpeg", "png"], accept_multiple_files=True,
        key=f"uploader_{st.session_state.uploader_n}",
        help=f"PDF, JPG or PNG. Up to {MAX_FILES_PER_BATCH} files, {MAX_FILE_MB} MB each. English invoices only.",
    )
    fresh = []
    for f in uploads or []:
        if (f.name, f.size) in st.session_state.seen:
            continue
        if f.size > MAX_FILE_MB * 1024 * 1024:
            st.html(f'<div class="iai-flag">Skipped {escape(f.name)}: bigger than {MAX_FILE_MB} MB.</div>')
            continue
        fresh.append(f)
    if len(fresh) > MAX_FILES_PER_BATCH:
        st.html(f'<div class="iai-flag">Only the first {MAX_FILES_PER_BATCH} files will be read in this batch.</div>')
        fresh = fresh[:MAX_FILES_PER_BATCH]

    live = st.empty()          # the file list while a batch runs
    if fresh:
        names = [f.name for f in fresh]
        live.html(ui.live_rows(names, ["Waiting"] * len(names), [None] * len(names)))
        if not is_signed_in():
            st.html('<div class="iai-flag">Reading your own files uses the Gemini key, so it needs a sign-in. '
                    "The samples and the Create invoice tab work without one.</div>")
            if st.button("Sign in to read these files", type="primary"):
                st.session_state.open_signin = True
                st.rerun()
        elif st.button(f"Read {len(fresh)} file{'s' if len(fresh) != 1 else ''}", type="primary"):
            api_key = secret("GEMINI_API_KEY")
            if not api_key:
                st.html('<div class="iai-flag">No Gemini API key is set. Add GEMINI_API_KEY to .env or your '
                        'secrets (see the README).</div>')
                st.stop()
            batch = [(f.name, f.getvalue()) for f in fresh]
            new = pipeline.process_many(
                batch, get_client(api_key),
                on_update=lambda stages, res: live.html(ui.live_rows(names, stages, res)))
            for rec, (name, data) in zip(new, batch):
                st.session_state.files[rec["id"]] = (name, data)
                st.session_state.seen.add((name, len(data)))
            records.extend(new)
            pipeline.apply_duplicates(records)
            st.session_state.last_batch = [r["id"] for r in new]
            ok = sum(r["status"] != "failed" for r in new)
            flagged = sum(r["status"] == "needs_review" for r in new)
            st.session_state.flash = (
                f"Read {ok} of {len(new)} files. {flagged} need a look in the Review tab."
                if ok else "None of the files could be read. The reasons are listed below.")
            st.session_state.uploader_n += 1
            st.rerun()
    elif uploads:
        st.caption("These files were already read. Open the Review tab.")
    if msg := st.session_state.pop("flash", None):
        st.caption(msg)

    batch_ids = st.session_state.get("last_batch", [])
    last = [r for r in records if r["id"] in batch_ids]
    if last:
        st.html('<div class="iai-heading">Last batch</div>')
        st.html(ui.batch_table(last))
    elif not fresh:
        ui.empty_state("", "No invoices yet",
                       "Drop PDFs or photos in the box above. To look around first, choose "
                       "Load sample invoices in the sidebar.")

# ----------------------------------------------------------------------------
# helpers for the review form
# ----------------------------------------------------------------------------
MONEY = ["subtotal", "discount", "tax", "other_charges", "total"]
LABELS = {"subtotal": "Subtotal", "discount": "Discount", "tax": "Tax", "other_charges": "Other charges",
          "total": "Total"}


def fmt_money(v) -> str:
    return "" if v is None else indian(v)


def parse_money(raw: str):
    """'' -> (None, ok). '1,234.50' -> (1234.5, ok). 'abc' -> (None, error)."""
    s = (raw or "").strip().replace(",", "").replace("₹", "").replace("$", "")
    if not s:
        return None, None
    try:
        return float(s), None
    except ValueError:
        return None, f"{raw!r} is not a number"


def collect_form(rec: dict, lines_df: pd.DataFrame) -> tuple[dict, list[str]]:
    rid, errors = rec["id"], []
    g = lambda k: (st.session_state.get(f"{rid}:{k}") or "").strip() or None  # noqa: E731
    data = {"vendor": g("vendor"), "invoice_number": g("invoice_number"),
            "invoice_date": g("invoice_date"), "currency": (g("currency") or None)}
    for m in MONEY:
        val, err = parse_money(st.session_state.get(f"{rid}:{m}", ""))
        data[m] = val
        if err:
            errors.append(f"{LABELS[m]}: {err}.")
    items = []
    for row in lines_df.to_dict("records"):
        vals = {k: (None if pd.isna(row.get(k)) else row.get(k)) for k in
                ("description", "quantity", "unit_price", "amount")}
        if any(v not in (None, "") for v in vals.values()):
            items.append(vals)
    data["line_items"] = items
    return data, errors


# ----------------------------------------------------------------------------
# TAB 2: Review  (queue on top, page on the left, fields on the right)
# ----------------------------------------------------------------------------
def next_in_queue(current_id: str | None) -> str | None:
    """The next file that still needs attention after `current_id`, wrapping round. None if the queue is clear."""
    todo = [r["id"] for r in records if r["status"] in ("needs_review", "failed")]
    if not todo:
        return None
    ids = [r["id"] for r in records]
    start = ids.index(current_id) + 1 if current_id in ids else 0
    for rid_ in ids[start:] + ids[:start]:
        if rid_ in todo and rid_ != current_id:
            return rid_
    return None


def go_to(rid_: str | None) -> None:
    st.session_state.cur = rid_
    st.session_state.q_n = st.session_state.get("q_n", 0) + 1      # new table key = selection cleared


with tab_rev:
    if not records:
        ui.empty_state("review", "Nothing to review yet",
                       "Extract some invoices in the Upload tab. Files that need a human look will be queued here.")
    else:
        pipeline.apply_duplicates(records)
        todo = [r for r in records if r["status"] in ("needs_review", "failed")]
        view = st.segmented_control("Queue", ["To review", "All files"], default="To review", key="flt",
                                    label_visibility="collapsed") or "To review"
        rows = todo if view == "To review" else records

        if not todo and view == "To review":
            ui.empty_state("review", "Nothing is waiting for review",
                           f"All {len(records)} files passed the checks or were approved. Open the Export tab to download them.")
        else:
            ui.html_note(f"{len(todo)} of {len(records)} files need attention. Pick a row to open it.")
            table = pd.DataFrame([{
                "File": r["filename"],
                "Vendor": r["data"].get("vendor") or "",
                "Total": indian(r["data"]["total"]) if r["data"].get("total") is not None else "",
                "Status": ui.STATUS[r["status"]][0],
                "Why": (r["reasons"][0] if r["reasons"] else "")[:90],
            } for r in rows])
            ev = st.dataframe(
                table, hide_index=True, width="stretch", height=min(40 + 35 * len(table), 220),
                on_select="rerun", selection_mode="single-row", key=f"queue_{view}_{st.session_state.get('q_n', 0)}",
                column_config={"Total": st.column_config.TextColumn("Total (INR)", alignment="right")},
            )
            picked = ev.selection.rows
            if picked:
                st.session_state.cur = rows[picked[0]]["id"]
            by_id = {r["id"]: r for r in records}
            if st.session_state.get("cur") not in by_id or (view == "To review" and by_id[st.session_state.cur] not in rows):
                st.session_state.cur = rows[0]["id"] if rows else None
            rec = by_id.get(st.session_state.cur)

            if rec is not None:
                rid = rec["id"]
                left, right = st.columns([1, 1], gap="large")

                # ---- LEFT: the invoice page on warm grey -----------------------------
                with left:
                    with st.container(key="doc"):
                        stored = st.session_state.files.get(rid)
                        flagged = flagged_values(rec)
                        located, missing, pngs = [], [], []
                        if stored:
                            key = tuple(sorted((k, v) for k, v in flagged.items() if v is not None))
                            pngs, located, missing = marked_pages(stored[1], stored[0], key)
                            if not pngs:
                                pngs = reader.render_preview(stored[1], stored[0])
                        elif rec.get("sample"):
                            pngs, located, missing = highlight.annotate(
                                [samples.render_page(rec["text"])], {k: v for k, v in flagged.items() if v is not None})
                        for png in pngs:
                            st.image(png, width="stretch")
                        if not pngs:
                            st.caption("No page preview is available for this file.")
                        absent = [highlight.FIELD_LABELS[k] for k, v in flagged.items() if v is None]
                        if located:
                            st.caption("Boxed on the page: " + ", ".join(located) + ".")
                        if missing or absent:
                            st.caption("Not found on the page: " + ", ".join(missing + absent) + ".")
                    with st.expander("Text read from the file", expanded=False):
                        st.text(rec["text"] or "(nothing)")
                    meta = f"Read as {rec['method'] or 'n/a'}"
                    if rec.get("ocr_confidence") is not None:
                        meta += f", OCR confidence {rec['ocr_confidence']:.0f}%"
                    st.caption(f"{meta} · {rec['seconds']} s · {rec['retries']} retries")

                # ---- RIGHT: fields with reasons under each ---------------------------
                with right:
                    st.markdown(f"**{rec['filename']}**")
                    ui.stamp(rec["status"])
                    if rec["status"] == "failed":
                        st.error(rec["error"] or "This file could not be read.")
                        st.caption("Nothing was extracted, so there is nothing to edit. "
                                   "Check the file is a clear PDF, JPG or PNG and try again.")
                        c1, c2 = st.columns(2)
                        if stored and c1.button("Try this file again", width="stretch"):
                            api_key = secret("GEMINI_API_KEY")
                            if not api_key:
                                st.error("No Gemini API key is set. Add it to `.env` first.")
                            else:
                                with st.spinner("Reading again..."):
                                    fresh_rec = pipeline.process_file(stored[0], stored[1], get_client(api_key))
                                fresh_rec["id"] = rid
                                records[records.index(rec)] = fresh_rec
                                drop_form_state(rid)
                                st.rerun()
                        if c2.button("Skip", width="stretch", key=f"skip_f_{rid}"):
                            go_to(next_in_queue(rid))
                            st.rerun()
                    else:
                        why = rec.get("fields", {})
                        ui.field_reasons(why.get("file"))
                        d = rec["data"]
                        seed = {"vendor": d.get("vendor") or "", "invoice_number": d.get("invoice_number") or "",
                                "invoice_date": d.get("invoice_date") or "", "currency": d.get("currency") or ""}
                        seed.update({m: fmt_money(d.get(m)) for m in MONEY})
                        for k, v in seed.items():              # first time only: put values in the boxes
                            st.session_state.setdefault(f"{rid}:{k}", v)

                        st.text_input("Vendor", key=f"{rid}:vendor")
                        ui.field_reasons(why.get("vendor"))
                        c1, c2 = st.columns(2)
                        with c1:
                            st.text_input("Invoice no.", key=f"{rid}:invoice_number")
                            ui.field_reasons(why.get("invoice_number"))
                        with c2:
                            st.text_input("Date (YYYY-MM-DD)", key=f"{rid}:invoice_date")
                            ui.field_reasons(why.get("invoice_date"))
                        c1, c2 = st.columns(2)
                        with c1:
                            st.text_input("Subtotal", key=f"{rid}:subtotal")
                            ui.field_reasons(why.get("subtotal"))
                        with c2:
                            st.text_input("Tax", key=f"{rid}:tax")
                            ui.field_reasons(why.get("tax"))
                        st.text_input("Total", key=f"{rid}:total")
                        ui.field_reasons(why.get("total"))
                        with st.expander("Discount, other charges, currency"):
                            e1, e2, e3 = st.columns(3)
                            e1.text_input("Discount", key=f"{rid}:discount")
                            e2.text_input("Other charges", key=f"{rid}:other_charges")
                            e3.text_input("Currency", key=f"{rid}:currency")
                            ui.field_reasons(why.get("discount", []) + why.get("other_charges", []))

                        st.markdown("**Line items**")
                        ui.field_reasons(why.get("lines"))
                        base = pd.DataFrame(d.get("line_items") or [],
                                            columns=["description", "quantity", "unit_price", "amount"])
                        lines_df = st.data_editor(
                            base, num_rows="dynamic", width="stretch", key=f"{rid}:lines", hide_index=True,
                            column_config={
                                "description": st.column_config.TextColumn("Description"),
                                "quantity": st.column_config.NumberColumn("Qty", format="%g"),
                                "unit_price": st.column_config.NumberColumn("Unit price", format="%.2f"),
                                "amount": st.column_config.NumberColumn("Amount", format="%.2f"),
                            })

                        b1, b2, b3 = st.columns([1, 0.8, 1.6])
                        do_recheck = b1.button("Re-check", width="stretch",
                                               help="Run all checks again on the values you edited.")
                        do_skip = b2.button("Skip", width="stretch", help="Leave it in the queue and open the next file.")
                        do_approve = b3.button("Approve and next", type="primary", width="stretch",
                                               help="You confirm these values are correct.")
                        if do_skip:
                            go_to(next_in_queue(rid))
                            st.rerun()
                        if do_recheck or do_approve:
                            new_data, errs = collect_form(rec, lines_df)
                            if errs:
                                st.error(" ".join(errs))
                            else:
                                nxt = next_in_queue(rid)
                                rec["data"] = InvoiceData.model_validate(new_data).model_dump()
                                pipeline.recheck(rec)
                                if do_approve:
                                    rec["approved_with_flags"] = bool(rec["reasons"])
                                    rec["status"] = "approved"
                                    go_to(nxt)
                                    st.toast(f"Approved {rec['filename']}")
                                else:
                                    st.toast("Checks re-run")
                                pipeline.apply_duplicates(records)
                                for m in MONEY + ["vendor", "invoice_number", "invoice_date", "currency"]:
                                    st.session_state.pop(f"{rid}:{m}", None)     # reload boxes from saved data
                                st.session_state.pop(f"{rid}:lines", None)
                                st.rerun()

# ----------------------------------------------------------------------------
# TAB 3: Export
# ----------------------------------------------------------------------------
with tab_exp:
    usable = [r for r in records if r["status"] != "failed"]
    if not usable:
        ui.empty_state("", "Nothing to export yet",
                       "Read some invoices in the Upload tab, or load the samples from the sidebar. "
                       "Then choose your columns here and download.")
    else:
        left, right = st.columns([1, 1.6], gap="large")
        with left:
            st.html('<div class="iai-heading">Columns</div>')
            chosen = st.multiselect(
                "Columns, in the order you pick them", list(exporter.COLUMN_LABELS),
                default=exporter.DEFAULT_COLUMNS, format_func=exporter.COLUMN_LABELS.get,
                help="The sheet follows this order. Remove one with the x; add it back to put it last.")
            if "source_file" not in chosen:
                chosen = ["source_file"] + chosen
                st.html('<div class="iai-flag">Original file name is always kept, so every row can be traced '
                        "to its file.</div>")
            include_review = st.toggle("Include invoices that still need review", value=False,
                                       help="They are marked Needs review in the Status column.")
        out = [r for r in usable if include_review or r["status"] != "needs_review"]
        skipped = len(usable) - len(out)

        with right:
            st.html('<div class="iai-heading">Preview</div>')
            if skipped:
                st.html(f'<div class="iai-flag">{skipped} invoice{"s" if skipped != 1 else ""} still need review '
                        "and are left out. Review them, or switch on the option on the left.</div>")
            if not out:
                ui.empty_state("", "No invoices are ready",
                               "Every invoice is flagged. Open the Review tab, approve them, then come back.")
            else:
                inv_df, _ = exporter.build_tables(out, chosen)
                money_cols = [exporter.COLUMN_LABELS[c] for c in ("subtotal", "discount", "tax", "other_charges", "total")
                              if c in chosen]
                shown = inv_df.head(5).copy()
                for c in money_cols:
                    shown[c] = [indian(v) if pd.notna(v) else "" for v in shown[c]]
                st.dataframe(shown, hide_index=True, width="stretch",
                             column_config={c: st.column_config.TextColumn(c, alignment="right") for c in money_cols})
                st.caption(f"Showing {len(shown)} of {len(out)} row{'s' if len(out) != 1 else ''}. "
                           "The file has all of them.")
                d1, d2, d3 = st.columns(3)
                d1.download_button("Download Excel", exporter.to_excel_bytes(out, chosen), "invoices.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   type="primary", width="stretch")
                d2.download_button("Download CSV", exporter.to_csv_bytes(out, chosen), "invoices.csv", "text/csv",
                                   width="stretch")
                d3.download_button("Line items CSV", exporter.to_csv_bytes(out, chosen, "lines"),
                                   "invoice_line_items.csv", "text/csv", width="stretch")

# ----------------------------------------------------------------------------
# TAB 4: Create invoice
# ----------------------------------------------------------------------------
with tab_new:
    create_ui.render()
