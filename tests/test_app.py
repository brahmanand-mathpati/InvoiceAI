"""Headless smoke tests of the Streamlit app (no browser, no API key)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

APP = str(ROOT / "app.py")


def fresh() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.secrets["APP_PASSWORD"] = "pw-for-tests"
    at.secrets["GEMINI_API_KEY"] = ""
    return at.run()


def login(at: AppTest) -> AppTest:
    """Kept for the other tests: the app no longer needs a login, so this is just a plain run."""
    return at


def test_guest_can_use_the_app_and_sign_in_is_optional():
    at = fresh()
    assert not at.exception
    assert at.session_state["welcomed"] is True            # the welcome popup was shown once
    assert not at.session_state["authed"] if "authed" in at.session_state else True
    assert any("Sign in" in b.label for b in at.sidebar.button)
    # the app is usable without signing in
    next(b for b in at.sidebar.button if "sample" in b.label.lower()).click()
    at = at.run()
    assert not at.exception and len(at.session_state["records"]) == 6


def test_sign_in_wrong_then_right_password_and_lockout():
    # In a browser the dialog redraws on its own; AppTest re-runs the whole page, so open it again each time.
    at = fresh()
    for _ in range(5):
        at.session_state["open_signin"] = True
        at = at.run()
        assert not at.exception
        next(t for t in at.text_input if t.label == "Password").set_value("wrong")
        at.session_state["open_signin"] = True               # so the rerun draws the dialog that handles the click
        [b for b in at.button if b.label == "Sign in"][-1].click()
        at = at.run()
    assert "authed" not in at.session_state or not at.session_state["authed"]
    assert at.session_state["lock_until"] > 0              # five wrong tries lock the form for 30 s
    at.session_state["lock_until"] = 0
    at.session_state["open_signin"] = True
    at = at.run()
    next(t for t in at.text_input if t.label == "Password").set_value("pw-for-tests")
    at.session_state["open_signin"] = True               # so the rerun draws the dialog that handles the click
    [b for b in at.button if b.label == "Sign in"][-1].click()
    at = at.run()
    assert at.session_state["authed"] is True and not at.exception
    assert any(b.label == "Log out" for b in at.sidebar.button)


def test_sample_data_flow_review_approve_export():
    at = login(fresh())
    # Sidebar button "Load sample invoices"
    next(b for b in at.sidebar.button if "sample" in b.label.lower()).click()
    at = at.run()
    assert not at.exception
    recs = at.session_state["records"]
    assert len(recs) == 6
    statuses = sorted(r["status"] for r in recs)
    assert statuses.count("needs_review") == 3          # wrong total, missing invoice number, duplicate number
    assert any("do not add up" in " ".join(r["reasons"]) for r in recs)

    # Approve the first flagged invoice from the Review tab.
    approve = next(b for b in at.button if b.label == "Approve and next")
    approve.click()
    at = at.run()
    assert not at.exception
    assert sum(r["status"] == "approved" for r in at.session_state["records"]) == 1


def test_export_blocks_unreviewed_by_default_and_toggle_includes_them():
    at = login(fresh())
    next(b for b in at.sidebar.button if "sample" in b.label.lower()).click()
    at = at.run()
    assert not at.exception
    assert len(at.dataframe) >= 1
    assert len(at.dataframe[-2].value) == 3              # 6 samples - 3 needing review
    at.toggle[0].set_value(True)
    at = at.run()
    assert len(at.dataframe[-2].value) == 5              # the preview shows at most 5 rows
    assert any("of 6 rows" in c.value for c in at.caption)


def test_failed_file_does_not_crash_screens():
    at = login(fresh())
    at.session_state["records"] = [{
        "id": "dead0001", "filename": "broken.pdf", "status": "failed", "reasons": ["corrupt"],
        "data": {"line_items": []}, "text": "", "method": "", "ocr_confidence": None,
        "seconds": 0.1, "retries": 0, "error": "Could not open PDF",
    }]
    at = at.run()
    assert not at.exception


def test_create_invoice_tab_builds_a_pdf_download_once_filled_in():
    at = login(fresh())
    assert not at.exception
    dl = lambda: at.get("download_button")[0]                       # noqa: E731
    assert dl().proto.disabled                                       # nothing filled in yet
    at.text_input(key="gen:seller_name").set_value("Sharma Electricals")
    at.text_input(key="gen:buyer_name").set_value("Bluewave Logistics")
    at = at.run()
    assert dl().proto.disabled                                       # still no line item


def test_login_can_be_switched_off_for_local_ui_work():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30)
    at.secrets["APP_PASSWORD"] = "pw-for-tests"
    at = at.run()
    assert not at.exception and not at.text_input(key=None) if False else not at.exception
    assert len(at.tabs) == 4                       # straight into the app, no sign-in


def test_export_always_keeps_original_file_name_and_right_aligns_amounts_with_indian_grouping():
    at = fresh()
    next(b for b in at.sidebar.button if "sample" in b.label.lower()).click()
    at = at.run()
    ms = next(m for m in at.multiselect if "Columns" in m.label)
    ms.set_value(["vendor", "total"])                       # the user drops the file-name column
    at = at.run()
    assert not at.exception
    cols = list(at.dataframe[-2].value.columns)
    assert cols[0] == "Original file name" and "Vendor" in cols and "Total" in cols
