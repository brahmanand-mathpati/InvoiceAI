"""Fast tests that need no API key and no internet. Run:  pytest -q"""
import io
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openpyxl
import pytest
from google.genai import errors as genai_errors

from invoiceai import checks, exporter, pipeline
from invoiceai.extractor import ExtractionError, extract_invoice
from invoiceai.schema import InvoiceData, LineItem

TODAY = date(2026, 12, 17)

TEXT = """ACME Traders Pvt Ltd
Invoice No: INV-2026-0042   Date: 05/03/2026
Widget A  2 x 500.00  1,000.00
Widget B  1 x 250.00    250.00
Subtotal 1,250.00
Discount 50.00
GST 18% 216.00
Shipping 20.00
Total 1,436.00"""


def good() -> InvoiceData:
    return InvoiceData(
        vendor="ACME Traders Pvt Ltd", invoice_number="INV-2026-0042",
        invoice_date="2026-03-05", currency="INR", subtotal=1250.0, discount=50.0,
        tax=216.0, other_charges=20.0, total=1436.0,
        line_items=[
            LineItem(description="Widget A", quantity=2, unit_price=500, amount=1000),
            LineItem(description="Widget B", quantity=1, unit_price=250, amount=250),
        ],
    )


# ---------------------------------------------------------------- checks
def test_clean_invoice_has_no_flags():
    assert checks.run_checks(good(), TEXT, today=TODAY).reasons == []


def test_wrong_total_is_flagged():
    d = good(); d.total = 1500.0
    r = checks.run_checks(d, TEXT.replace("1,436.00", "1,500.00"), today=TODAY)
    assert any("do not add up" in x for x in r.reasons)


def test_line_items_not_matching_subtotal():
    d = good(); d.line_items[0].amount = 900.0
    r = checks.run_checks(d, TEXT, today=TODAY)
    assert any("Line items add up" in x for x in r.reasons)


def test_missing_key_field():
    d = good(); d.invoice_number = None
    assert any("Invoice number is missing" in x for x in checks.run_checks(d, TEXT, today=TODAY).reasons)


def test_value_not_in_document_is_flagged():
    d = good(); d.vendor = "Totally Invented Ltd"
    assert any("not found in the document" in x for x in checks.run_checks(d, TEXT, today=TODAY).reasons)


def test_future_and_ancient_dates():
    d = good(); d.invoice_date = "2027-03-05"
    assert any("future" in x for x in checks.run_checks(d, TEXT, today=TODAY).reasons)
    d.invoice_date = "2015-03-05"
    assert any("5 years" in x for x in checks.run_checks(d, TEXT, today=TODAY).reasons)


def test_poor_scan_flag():
    assert any("Poor scan" in x for x in checks.run_checks(good(), TEXT, ocr_confidence=40, today=TODAY).reasons)


@pytest.mark.parametrize("value,text", [
    (1436.0, "Total 1,436.00"), (1436.0, "Total 1436"), (123456.0, "Rs 1,23,456.00"),
    (1234.5, "Summe 1.234,50 EUR"),
])
def test_number_matching_formats(value, text):
    assert checks.number_in_text(value, text)


def test_number_not_present():
    assert not checks.number_in_text(999.0, "Total 1,436.00")


# ---------------------------------------------------------------- export safety
@pytest.mark.parametrize("evil", ['=HYPERLINK("http://x","y")', "+1+1", "-2+3", "@SUM(A1)", "\t=1+1"])
def test_formula_injection_neutralised(evil):
    assert exporter.safe_cell(evil).startswith("'")


def test_normal_text_and_numbers_untouched():
    assert exporter.safe_cell("ACME") == "ACME"
    assert exporter.safe_cell(-5.0) == -5.0


def make_record(vendor="ACME", name="a.pdf"):
    d = good().model_dump(); d["vendor"] = vendor
    return {"filename": name, "status": "ready", "reasons": [], "data": d}


def test_excel_and_csv_have_filename_and_safe_cells():
    recs = [make_record('=cmd|"/c calc"!A1', "evil.pdf"), make_record("Fine Ltd", "ok.pdf")]
    cols = ["source_file", "total", "vendor"]       # user-chosen order
    wb = openpyxl.load_workbook(io.BytesIO(exporter.to_excel_bytes(recs, cols)))
    ws = wb["Invoices"]
    assert [c.value for c in ws[1]] == ["Original file name", "Total", "Vendor"]
    assert ws["A2"].value == "evil.pdf" and ws["A3"].value == "ok.pdf"
    assert ws["C2"].value.startswith("'=") and ws["C2"].data_type == "s"
    lines = wb["Line items"]
    assert lines["A2"].value == "evil.pdf"          # file name kept on every line row
    csv = exporter.to_csv_bytes(recs, cols).decode("utf-8-sig")
    assert csv.splitlines()[0] == "Original file name,Total,Vendor"
    assert "'=cmd" in csv


# ---------------------------------------------------------------- retries
class _Interaction:
    def __init__(self, text): self.output_text = text


class FlakyClient:
    """Fails `fails` times with the given error, then answers."""
    def __init__(self, fails, error):
        self.calls, self._fails, self._error = 0, fails, error
        self.interactions = self
        self.kwargs = None

    def create(self, **kwargs):
        self.calls += 1
        self.kwargs = kwargs
        if self.calls <= self._fails:
            raise self._error
        return _Interaction(good().model_dump_json())


def _server_error():
    return genai_errors.ServerError(503, {"error": {"message": "busy", "status": "UNAVAILABLE"}})


def _client_error(code):
    return genai_errors.ClientError(code, {"error": {"message": "x", "status": "X"}})


def test_retries_then_succeeds_and_uses_delays():
    delays = []
    c = FlakyClient(2, _server_error())
    data, retries = extract_invoice("text", c, sleep=delays.append)
    assert data.vendor == "ACME Traders Pvt Ltd" and retries == 2 and c.calls == 3
    assert delays[0] < delays[1]                      # delay grows
    assert c.kwargs["store"] is False                 # storage is switched off
    assert c.kwargs["model"] == "gemini-3.8-flash"


def test_rate_limit_is_retried_but_bad_key_is_not():
    assert extract_invoice("t", FlakyClient(1, _client_error(429)), sleep=lambda s: None)[1] == 1
    c = FlakyClient(5, _client_error(403))
    with pytest.raises(ExtractionError, match="API key"):
        extract_invoice("t", c, sleep=lambda s: None)
    assert c.calls == 1


def test_gives_up_after_max_attempts():
    c = FlakyClient(99, _server_error())
    with pytest.raises(ExtractionError, match="Gave up"):
        extract_invoice("t", c, sleep=lambda s: None)
    assert c.calls == 4


# ---------------------------------------------------------------- one failure must not stop the rest
def test_one_bad_file_does_not_stop_the_batch(monkeypatch):
    from invoiceai import reader

    def fake_read(data, filename):
        if filename == "bad.pdf":
            raise reader.ReadError("corrupt")
        return reader.ReadResult(text=TEXT, method="digital", pages=1)

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    fake_extract = lambda text, client: (good(), 0)
    files = [("a.pdf", b"x"), ("bad.pdf", b"x"), ("c.pdf", b"x")]
    out = pipeline.process_many(files, None, extract=fake_extract)
    assert [r["filename"] for r in out] == ["a.pdf", "bad.pdf", "c.pdf"]
    assert [r["status"] for r in out] == ["ready", "failed", "ready"]


def test_crash_in_extractor_becomes_failed_record(monkeypatch):
    from invoiceai import reader
    monkeypatch.setattr(pipeline, "read_document",
                        lambda d, f: reader.ReadResult(text=TEXT, method="digital", pages=1))

    def boom(text, client):
        raise RuntimeError("kaboom")
    rec = pipeline.process_file("x.pdf", b"x", None, extract=boom)
    assert rec["status"] == "failed" and "kaboom" in rec["error"]


# ------------------------------------------------- plain-English reasons, per field, duplicates
def test_total_reason_is_plain_english_and_sits_under_total():
    d = good(); d.total = 1486.0                         # 50.00 too high
    r = checks.run_checks(d, TEXT.replace("1,436.00", "1,486.00"), today=TODAY)
    msg = r.fields["total"][0]
    assert "1,250.00 - 50.00 + 216.00 + 20.00 = 1,436.00" in msg
    assert "Extracted total is 50.00 higher." in msg


def test_indian_grouping_in_reasons():
    d = good(); d.subtotal = 1234567.0; d.total = 5.0
    r = checks.run_checks(d, TEXT, today=TODAY)
    assert any("12,34,567.00" in m for m in r.fields["total"])


def test_reasons_are_grouped_by_field():
    d = good(); d.invoice_date = "2026-13-45"
    r = checks.run_checks(d, TEXT, today=TODAY)
    assert "invoice_date" in r.fields and r.reasons == [m for v in r.fields.values() for m in v]


def _rec(name, vendor, number, status="ready"):
    return {"id": name, "filename": name, "status": status, "reasons": [], "fields": {},
            "data": {"vendor": vendor, "invoice_number": number}}


def test_duplicate_invoice_number_for_same_vendor_is_flagged_and_can_clear():
    a, b, c = _rec("a.pdf", "Sharma", "SE-1"), _rec("b.pdf", "SHARMA ", "se 1"), _rec("c.pdf", "Other Co", "SE-1")
    recs = [a, b, c]
    pipeline.apply_duplicates(recs)
    pipeline.apply_duplicates(recs)                      # calling twice must not pile up reasons
    assert a["status"] == "ready" and c["status"] == "ready"
    assert b["status"] == "needs_review" and len(b["reasons"]) == 1
    assert "a.pdf" in b["fields"]["invoice_number"][0]
    b["data"]["invoice_number"] = "SE-2"                  # the user fixes the number
    pipeline.apply_duplicates(recs)
    assert b["status"] == "ready" and b["reasons"] == [] and "invoice_number" not in b["fields"]


def test_daily_quota_fails_fast_with_a_clear_message():
    err = genai_errors.ClientError(429, {"error": {"status": "RESOURCE_EXHAUSTED", "message":
        "Quota exceeded: Generate content requests per day limit exceeded on Free Tier. quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier"}})
    c = FlakyClient(99, err)
    with pytest.raises(ExtractionError, match="daily request limit"):
        extract_invoice("t", c, sleep=lambda s: None)
    assert c.calls == 1                                # no pointless retries


def test_client_has_sdk_retries_switched_off():
    from invoiceai.extractor import make_client
    assert make_client("test-key")._api_client._http_options.retry_options.attempts == 1


class _InteractionsStyleError(Exception):
    """The Interactions API raises errors that carry .status_code (not .code)."""
    def __init__(self, status_code, message="x"):
        super().__init__(message)
        self.status_code = status_code


def test_interactions_style_errors_are_classified_by_status_code():
    assert extract_invoice("t", FlakyClient(1, _InteractionsStyleError(500)), sleep=lambda s: None)[1] == 1
    c = FlakyClient(5, _InteractionsStyleError(401))
    with pytest.raises(ExtractionError, match="API key"):
        extract_invoice("t", c, sleep=lambda s: None)
    assert c.calls == 1
    daily = _InteractionsStyleError(429, "limit: 20 requests per day on Free Tier")
    c = FlakyClient(5, daily)
    with pytest.raises(ExtractionError, match="daily request limit"):
        extract_invoice("t", c, sleep=lambda s: None)
    assert c.calls == 1


def test_tax_printed_as_cgst_plus_sgst_halves_is_not_flagged():
    d = good(); d.tax = 216.0
    text = TEXT.replace("GST 18% 216.00", "CGST 9% 108.00\nSGST 9% 108.00")
    assert checks.run_checks(d, text, today=TODAY).reasons == []
    d2 = good(); d2.tax = 300.0                           # neither the total nor its halves are printed
    assert any("Tax 300.00" in m for m in checks.run_checks(d2, text, today=TODAY).reasons)


def test_process_many_reports_stages_and_keeps_order_when_one_file_fails():
    from invoiceai import pipeline
    seen: list[list[str]] = []
    batch = [("a.png", b"not an image"), ("b.png", b"also not")]
    out = pipeline.process_many(batch, None, on_update=lambda st, res: seen.append(list(st)))
    assert [r["filename"] for r in out] == ["a.png", "b.png"]
    assert all(r["status"] == "failed" for r in out)       # unreadable, but nothing raised
    assert seen and seen[-1] == ["Done", "Done"]


def test_process_file_calls_stage_in_order():
    from invoiceai import pipeline
    got: list[str] = []
    pipeline.process_file("x.png", b"junk", None, stage=got.append)
    assert got[0] == "Reading"
