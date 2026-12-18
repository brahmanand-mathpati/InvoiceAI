"""The "Create invoice" tab: a form on the left, a live PDF preview on the right."""
from __future__ import annotations

import re
from datetime import date, timedelta
from html import escape

import pandas as pd
import streamlit as st

from . import generator, ui
from .money import indian

TERMS = {"On receipt": 0, "In 7 days": 7, "In 15 days": 15, "In 30 days": 30, "In 45 days": 45}
EMPTY_ITEMS = pd.DataFrame([{"description": "", "hsn": "", "qty": 1.0, "rate": 0.0, "gst": 18}])


def _party(prefix: str, heading: str) -> generator.Party:
    st.markdown(f"**{heading}**")
    name = st.text_input("Business or person name", key=f"gen:{prefix}_name")
    address = st.text_area("Address", key=f"gen:{prefix}_address", height=78)
    gstin = st.text_input("GSTIN (optional)", key=f"gen:{prefix}_gstin", max_chars=15)
    contact = st.text_input("Phone or email (optional)", key=f"gen:{prefix}_contact")
    return generator.Party(name, address, gstin, contact)


def _items(df: pd.DataFrame) -> list[generator.Item]:
    out = []
    for row in df.to_dict("records"):
        num = lambda k, d: d if pd.isna(row.get(k)) else float(row.get(k))  # noqa: E731
        out.append(generator.Item(str(row.get("description") or ""), str(row.get("hsn") or ""),
                                  num("qty", 0.0), num("rate", 0.0), num("gst", 18.0)))
    return out


def render() -> None:
    left, right = st.columns([1.05, 1], gap="large")

    with left:
        c1, c2, c3 = st.columns(3)
        number = c1.text_input("Invoice no.", value=f"INV-{date.today().year}-0001", key="gen:number")
        issued = c2.date_input("Invoice date", date.today(), key="gen:issued", format="DD/MM/YYYY")
        terms = c3.selectbox("Payment due", list(TERMS), index=2, key="gen:terms")

        l1, l2 = st.columns([2, 1])
        layout = l1.selectbox("Layout", list(generator.LAYOUTS), format_func=generator.LAYOUTS.get, key="gen:layout",
                              help="Changes only how the PDF looks. The numbers stay the same.")
        accent = l2.color_picker("Accent colour", "#0C5B6D", key="gen:accent",
                                 help="Used for the title, the header band and the total.")

        a, b = st.columns(2, gap="medium")
        with a:
            seller = _party("seller", "Billed by (you)")
        with b:
            buyer = _party("buyer", "Billed to (client)")

        t1, t2 = st.columns(2)
        charge_gst = t1.toggle("Charge GST", value=True, key="gen:gst")
        interstate = t2.toggle("Interstate sale (IGST)", value=False, key="gen:igst", disabled=not charge_gst,
                               help="Off: tax is split into CGST and SGST. On: a single IGST line.")

        st.markdown("**Items**")
        df = st.data_editor(
            EMPTY_ITEMS, num_rows="dynamic", width="stretch", hide_index=True, key="gen:items",
            column_config={
                "description": st.column_config.TextColumn("Item or service", width="large"),
                "hsn": st.column_config.TextColumn("HSN/SAC", width="small"),
                "qty": st.column_config.NumberColumn("Qty", min_value=0.0, format="%g", width="small"),
                "rate": st.column_config.NumberColumn("Rate (INR)", min_value=0.0, format="%.2f", width="small"),
                "gst": st.column_config.SelectboxColumn("GST %", options=generator.GST_RATES, width="small"),
            })
        d1, d2 = st.columns(2)
        discount = d1.number_input("Discount (INR, off the subtotal)", min_value=0.0, step=100.0, format="%.2f", key="gen:discount")
        other = d2.number_input("Other charges (INR, not taxed)", min_value=0.0, step=50.0, format="%.2f", key="gen:other")
        notes = st.text_area("Notes and terms", key="gen:notes", height=78,
                             placeholder="Payment within 15 days. Late fee, refund or delivery terms go here.")
        bank = st.text_area("Payment details", key="gen:bank", height=78,
                            placeholder="Bank name, account number, IFSC, UPI id")
        logo_file = st.file_uploader("Logo (optional)", type=["png", "jpg", "jpeg"], key="gen:logo",
                                     help="Shown top right of the PDF. Up to 2 MB.")
        logo = logo_file.getvalue() if logo_file and logo_file.size <= 2 * 1024 * 1024 else None
        if logo_file and logo is None:
            st.html('<div class="iai-flag">That logo is over 2 MB, so it was left out.</div>')

    inv = generator.Invoice(
        number=number.strip(), issued=issued, due=issued + timedelta(days=TERMS[terms]), seller=seller, buyer=buyer,
        items=_items(df), charge_gst=charge_gst, interstate=interstate, discount=discount, other_charges=other,
        notes=notes, bank=bank, logo=logo, layout=layout, accent=accent)
    todo = generator.problems(inv)
    if not inv.number:
        todo.insert(0, "Add an invoice number.")
    totals = generator.compute(inv)
    pdf = generator.build_pdf(inv)

    with right:
        st.html(f'<p class="iai-counts">Total <b class="num">₹{escape(indian(totals.grand))}</b>'
                + (f' &nbsp;·&nbsp; GST <b class="num">₹{escape(indian(totals.tax))}</b>' if charge_gst else "")
                + "</p>")
        if todo:
            ui.field_reasons(todo)
        with st.container(key="docgen"):
            st.image(generator.render_pdf_page(pdf), width="stretch")
        safe = re.sub(r"[^\w.-]+", "_", inv.number) or "invoice"
        st.download_button("Download PDF", pdf, file_name=f"{safe}.pdf", mime="application/pdf", type="primary",
                           disabled=bool(todo), width="stretch",
                           help="Fill in the points listed above first." if todo else "Saves the invoice as a PDF.")
        st.caption("Nothing is saved on the server. Closing this tab clears the form.")
