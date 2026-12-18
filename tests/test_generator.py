"""Invoice maker: maths, amount in words, PDF. No network."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from invoiceai import checks, generator as g, reader
from invoiceai.schema import InvoiceData, LineItem


def sample(**kw) -> g.Invoice:
    inv = g.Invoice(
        number="INV-2026-0001", issued=date(2026, 12, 17), due=date(2027, 1, 1),
        seller=g.Party("Sharma Electricals", "12 Market Road\nPune 411001", "27AAPFU0939F1ZV", "98200 00000"),
        buyer=g.Party("Bluewave Logistics", "Delhi", "", ""),
        items=[g.Item("LED panel 40W", "9405", 10, 650.0, 18), g.Item("Wiring kit", "8544", 4, 1200.0, 18)],
        discount=300.0, notes="Payment within 15 days.", bank="HDFC Bank, A/c 0000, IFSC HDFC0000001")
    for k, v in kw.items():
        setattr(inv, k, v)
    return inv


def test_totals_with_discount_spread_over_lines():
    t = g.compute(sample())
    assert (t.subtotal, t.discount, t.taxable, t.tax, t.grand) == (11300.0, 300.0, 11000.0, 1980.0, 12980.0)
    assert t.by_rate == {18: (11000.0, 1980.0)}


def test_mixed_rates_and_round_off():
    inv = sample(items=[g.Item("A", "", 3, 33.33, 5), g.Item("B", "", 1, 100.0, 12)], discount=0.0, other_charges=10.0)
    t = g.compute(inv)
    assert set(t.by_rate) == {5, 12}
    assert t.grand == round(t.taxable + t.tax + t.other) and abs(t.round_off) < 0.5


def test_no_gst_and_discount_cannot_exceed_subtotal():
    t = g.compute(sample(charge_gst=False, discount=999999.0))
    assert t.tax == 0.0 and t.discount == t.subtotal and t.grand == 0.0


def test_amount_in_words_indian_system():
    assert g.rupees_in_words(29904) == "Rupees Twenty Nine Thousand Nine Hundred Four Only"
    assert g.rupees_in_words(12345678) == "Rupees One Crore Twenty Three Lakh Forty Five Thousand Six Hundred Seventy Eight Only"
    assert g.rupees_in_words(0) == "Rupees Zero Only"
    assert g.rupees_in_words(100.5) == "Rupees One Hundred and Fifty Paise Only"
    assert g.rupees_in_words(100000) == "Rupees One Lakh Only"


def test_problems_are_plain_english():
    assert g.problems(sample()) == []
    bad = sample(seller=g.Party("", "", "BADGSTIN"), items=[])
    msgs = " ".join(g.problems(bad))
    assert "name of the business" in msgs and "at least one line" in msgs and "BADGSTIN" in msgs


def test_pdf_is_valid_and_readable_by_our_own_extractor_checks():
    inv = sample()
    pdf = g.build_pdf(inv)
    assert pdf.startswith(b"%PDF")
    doc = reader.read_document(pdf, "made.pdf")
    assert "INV-2026-0001" in doc.text and "12,980.00" in doc.text and "Twenty Nine" not in doc.text
    t = g.compute(inv)
    data = InvoiceData(vendor="Sharma Electricals", invoice_number="INV-2026-0001", invoice_date="2026-12-17",
                       currency="INR", subtotal=t.subtotal, discount=t.discount, tax=t.tax, total=t.grand,
                       line_items=[LineItem(description="LED panel 40W", quantity=10, unit_price=650.0, amount=6500.0),
                                   LineItem(description="Wiring kit", quantity=4, unit_price=1200.0, amount=4800.0)])
    assert checks.run_checks(data, doc.text, today=date(2026, 12, 18)).reasons == []


def test_pdf_with_igst_logo_and_hostile_text_does_not_break():
    from PIL import Image
    import io
    buf = io.BytesIO(); Image.new("RGB", (200, 80), "#1F5C46").save(buf, format="PNG")
    inv = sample(interstate=True, logo=buf.getvalue(), notes="<b>bold</b> & <script>x</script>\nline 2")
    pdf = g.build_pdf(inv)
    assert pdf.startswith(b"%PDF") and len(g.render_pdf_page(pdf)) > 1000


def test_every_layout_makes_a_valid_pdf_with_the_same_numbers():
    expected = g.compute(sample())
    for name in g.LAYOUTS:
        inv = sample(layout=name, accent="#B03A2E")
        pdf = g.build_pdf(inv)
        assert pdf.startswith(b"%PDF"), name
        doc = reader.read_document(pdf, f"{name}.pdf")
        assert "INV-2026-0001" in doc.text and f"{expected.grand:,.2f}" in doc.text, name
        assert "Sharma Electricals" in doc.text and "Bluewave Logistics" in doc.text, name


def test_unknown_layout_and_bad_accent_fall_back_instead_of_crashing():
    pdf = g.build_pdf(sample(layout="nope", accent="not-a-colour"))
    assert pdf.startswith(b"%PDF")


def test_layouts_with_many_items_flow_onto_a_second_page():
    import pymupdf
    items = [g.Item(f"Item {i}", "1000", 1, 100.0 + i, 18) for i in range(70)]
    for name in ("banner", "boxed", "compact"):
        pdf = g.build_pdf(sample(layout=name, items=items))
        assert len(pymupdf.open(stream=pdf, filetype="pdf")) >= 2 or name == "compact"
