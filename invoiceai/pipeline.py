"""Glue: file bytes -> text -> Gemini -> checks -> one record.

A "record" is a plain dict so Streamlit can keep it in session_state easily:
    filename, status, reasons, data, text, method, ocr_confidence,
    seconds, retries, error
status is one of: "ready", "needs_review", "approved", "failed".
"""
from __future__ import annotations

import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from typing import Callable

from . import checks
from .extractor import ExtractionError, extract_invoice
from .reader import ReadError, read_document
from .schema import InvoiceData

MAX_WORKERS = 3   # a few files at once; gentle on the API rate limit and CPU


def _status_from(result: checks.CheckResult) -> str:
    return "needs_review" if result.flagged else "ready"


def process_file(filename: str, data: bytes, client, extract=extract_invoice,
                 stage: Callable[[str], None] | None = None) -> dict:
    """Process ONE file. Never raises: any problem becomes a 'failed' record.

    `stage` is told "Reading", then "Extracting", so a screen can show where each file is."""
    say = stage or (lambda _s: None)
    started = time.perf_counter()
    rec: dict = {
        "id": uuid.uuid4().hex[:8],
        "filename": filename,
        "status": "failed",
        "reasons": [],
        "fields": {},          # the same reasons, grouped by field (see checks.CheckResult)
        "data": InvoiceData().model_dump(),
        "text": "",
        "method": "",
        "ocr_confidence": None,
        "seconds": 0.0,
        "retries": 0,
        "error": None,
    }
    try:
        say("Reading")
        doc = read_document(data, filename)
        rec.update(text=doc.text, method=doc.method, ocr_confidence=doc.ocr_confidence)
        if not doc.text.strip():
            raise ReadError("No readable text was found in this file.")
        say("Extracting")
        parsed, retries = extract(doc.text, client)
        result = checks.run_checks(parsed, doc.text, doc.ocr_confidence)
        if doc.warnings:
            result.reasons.extend(doc.warnings)
        rec.update(
            data=parsed.model_dump(),
            reasons=result.reasons,
            fields=result.fields,
            status=_status_from(result) if not doc.warnings else "needs_review",
            retries=retries,
        )
    except (ReadError, ExtractionError) as exc:
        rec["error"] = str(exc)
        rec["reasons"] = [str(exc)]
    except Exception as exc:  # noqa: BLE001 - one bad file must never stop the batch
        rec["error"] = f"Unexpected error: {type(exc).__name__}: {exc}"
        rec["reasons"] = [rec["error"]]
    rec["seconds"] = round(time.perf_counter() - started, 2)
    return rec


def process_many(
    files: list[tuple[str, bytes]],
    client,
    on_progress: Callable[[int, int, dict], None] | None = None,
    extract=extract_invoice,
    on_update: Callable[[list[str], list[dict | None]], None] | None = None,
) -> list[dict]:
    """Process files a few at a time. Results keep the upload order.

    `on_update(stages, results)` is called from THIS thread about every 0.3 s and after each file finishes,
    so a screen can redraw its file list safely. stages[i] is Waiting, Reading, Extracting or Done."""
    n = len(files)
    results: list[dict | None] = [None] * n
    stages = ["Waiting"] * n

    def setter(i: int):
        return lambda s: stages.__setitem__(i, s)

    done = 0
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(process_file, name, data, client, extract, setter(i)): i
                   for i, (name, data) in enumerate(files)}
        pending = set(futures)
        while pending:
            finished, pending = wait(pending, timeout=0.3, return_when=FIRST_COMPLETED)
            for fut in finished:
                i = futures[fut]
                results[i] = fut.result()      # process_file never raises
                stages[i] = "Done"
                done += 1
                if on_progress:
                    on_progress(done, n, results[i])
            if on_update:
                on_update(list(stages), list(results))
    return [r for r in results if r is not None]


def recheck(rec: dict) -> dict:
    """Re-run the checks on the (possibly edited) values. No API call needed."""
    parsed = InvoiceData.model_validate(rec["data"])
    result = checks.run_checks(parsed, rec["text"], rec.get("ocr_confidence"))
    rec["reasons"] = result.reasons
    rec["fields"] = result.fields
    rec["status"] = _status_from(result)
    return rec


DUP_MARK = "Duplicate: "


def apply_duplicates(records: list[dict]) -> None:
    """Flag a second invoice with the same number from the same vendor. Safe to call repeatedly."""
    def norm(x) -> str:
        return "".join(ch for ch in str(x or "").lower() if ch.isalnum())

    first_seen: dict[tuple[str, str], dict] = {}
    for rec in records:
        if rec["status"] == "failed":
            continue
        # forget an old duplicate flag, then decide again
        rec["reasons"] = [r for r in rec["reasons"] if not r.startswith(DUP_MARK)]
        rec.setdefault("fields", {})["invoice_number"] = [
            r for r in rec["fields"].get("invoice_number", []) if not r.startswith(DUP_MARK)]
        if not rec["fields"]["invoice_number"]:
            del rec["fields"]["invoice_number"]
        if rec["status"] == "needs_review" and not rec["reasons"]:
            rec["status"] = "ready"
        key = (norm(rec["data"].get("vendor")), norm(rec["data"].get("invoice_number")))
        if not key[0] or not key[1]:
            continue
        other = first_seen.setdefault(key, rec)
        if other is not rec and rec["status"] != "approved":
            msg = (f"{DUP_MARK}invoice number {rec['data']['invoice_number']} from "
                   f"{rec['data']['vendor']} is already in {other['filename']}.")
            rec["reasons"].append(msg)
            rec["fields"].setdefault("invoice_number", []).append(msg)
            rec["status"] = "needs_review"
