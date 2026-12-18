"""Measure how well InvoiceAI does on the generated test set.

    python tests/evaluate.py                 # LIVE: calls Gemini (needs GEMINI_API_KEY), the real test
    python tests/evaluate.py --limit 20      # live, on a random sample of 20 files (cheaper)
    python tests/evaluate.py --oracle        # NO API: pretend the AI was perfect, test reading + flags

Reports: accuracy per field, average seconds per invoice, how many were flagged, wrong-total
invoices caught, and SILENT ERRORS (a wrong value that was NOT flagged). Results are printed and
saved to tests/results/report.md and tests/results/results.csv.

Targets: key fields >= 90%, < 10 s per invoice, zero silent errors.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import statistics
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from invoiceai import checks, pipeline  # noqa: E402
from invoiceai.extractor import MODEL, make_client  # noqa: E402
from invoiceai.reader import ReadError, read_document, tesseract_available  # noqa: E402
from invoiceai.schema import InvoiceData, LineItem  # noqa: E402

FIELDS = ["vendor", "invoice_number", "invoice_date", "subtotal", "discount", "tax",
          "other_charges", "total", "line_items"]
KEY_FIELDS = ["vendor", "invoice_number", "invoice_date", "total"]
TARGET_ACCURACY, TARGET_SECONDS = 0.90, 10.0


# ------------------------------------------------------------------ helpers
def load_api_key() -> str:
    from invoiceai.envfile import load_env
    load_env()
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        if os.environ.get(name):
            return os.environ[name]
    p = ROOT / ".streamlit" / "secrets.toml"
    if p.exists():
        return str(tomllib.loads(p.read_text(encoding="utf-8")).get("GEMINI_API_KEY", "") or "")
    return ""


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def money_eq(a, b) -> bool:
    return abs((a or 0.0) - (b or 0.0)) < 0.01     # None and 0 mean the same thing here


def compare(data: dict, label: dict) -> dict[str, bool]:
    truth_lines = json.loads(label["line_items"])
    got_lines = data.get("line_items") or []
    amounts_ok = (
        len(got_lines) == len(truth_lines)
        and all(money_eq(g, t) for g, t in zip(
            sorted((x.get("amount") or 0.0) for x in got_lines),
            sorted(x["amount"] for x in truth_lines)))
    )
    res = {
        "vendor": norm(data.get("vendor")) == norm(label["vendor"]),
        "invoice_number": norm(data.get("invoice_number")) == norm(label["invoice_number"]),
        "invoice_date": (data.get("invoice_date") or "") == label["invoice_date"],
        "line_items": amounts_ok,
    }
    for m in ("subtotal", "discount", "tax", "other_charges", "total"):
        res[m] = money_eq(data.get(m), float(label[m]))
    return res


def oracle_data(label: dict) -> InvoiceData:
    return InvoiceData(
        vendor=label["vendor"], invoice_number=label["invoice_number"], invoice_date=label["invoice_date"],
        currency="INR", subtotal=float(label["subtotal"]), discount=float(label["discount"]) or None,
        tax=float(label["tax"]), other_charges=float(label["other_charges"]) or None,
        total=float(label["total"]), line_items=[LineItem(**li) for li in json.loads(label["line_items"])])


# ------------------------------------------------------------------ running
def run_one(label: dict, inv_dir: Path, client, oracle: bool) -> dict:
    path = inv_dir / label["file"]
    data = path.read_bytes()
    if not oracle:
        rec = pipeline.process_file(path.name, data, client)
        return rec
    # ORACLE: read the document for real, but use the true labels instead of the AI.
    t0 = time.perf_counter()
    rec = {"filename": path.name, "status": "failed", "reasons": [], "error": None, "retries": 0,
           "data": oracle_data(label).model_dump(), "ocr_confidence": None, "method": ""}
    try:
        doc = read_document(data, path.name)
        res = checks.run_checks(oracle_data(label), doc.text, doc.ocr_confidence)
        rec.update(status="needs_review" if res.flagged else "ready", reasons=res.reasons,
                   ocr_confidence=doc.ocr_confidence, method=doc.method)
    except ReadError as exc:
        rec.update(error=str(exc), reasons=[str(exc)])
    rec["seconds"] = round(time.perf_counter() - t0, 2)
    return rec


def pct(n: int, d: int) -> str:
    return f"{(100 * n / d):.1f}%" if d else "n/a"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(ROOT / "tests" / "data"))
    ap.add_argument("--limit", type=int, default=0, help="only evaluate a random sample of N files")
    ap.add_argument("--workers", type=int, default=1, help="files in parallel (1 = fairest timing)")
    ap.add_argument("--oracle", action="store_true", help="no API: pretend the AI was perfect")
    ap.add_argument("--out", default=str(ROOT / "tests" / "results"))
    a = ap.parse_args()

    data_dir = Path(a.data)
    labels = list(csv.DictReader(open(data_dir / "labels.csv", encoding="utf-8")))
    if a.limit and a.limit < len(labels):
        labels = random.Random(1).sample(labels, a.limit)
    client = None
    if not a.oracle:
        key = load_api_key()
        if not key:
            print("No GEMINI_API_KEY found (environment or .streamlit/secrets.toml).\n"
                  "Add it, or run with --oracle to test everything except the AI.")
            return 2
        client = make_client(key)
    if not tesseract_available():
        print("NOTE: Tesseract is not installed, so the scanned files will fail to read.\n")

    print(f"Evaluating {len(labels)} files ({'ORACLE mode, no API' if a.oracle else 'LIVE, model ' + MODEL})...")
    wall0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        recs = list(pool.map(lambda lb: run_one(lb, data_dir / "invoices", client, a.oracle), labels))
    wall = time.perf_counter() - wall0

    # ---------------- score
    rows, silent, false_alarms = [], [], []
    for lb, rec in zip(labels, recs):
        ok = compare(rec["data"], lb) if rec["status"] != "failed" else {f: False for f in FIELDS}
        all_ok = all(ok.values())
        flagged = rec["status"] in ("needs_review", "failed")
        wrong = [f for f, v in ok.items() if not v]
        if wrong and not flagged:
            silent.append((lb["file"], wrong))
        if flagged and all_ok and not int(lb["wrong_total"]):
            false_alarms.append((lb["file"], rec["reasons"][:2]))
        rows.append({"file": lb["file"], "kind": lb["kind"], "wrong_total": lb["wrong_total"],
                     "status": rec["status"], "seconds": rec["seconds"], "retries": rec.get("retries", 0),
                     "ocr_conf": "" if rec.get("ocr_confidence") is None else round(rec["ocr_confidence"]),
                     **{f"ok_{f}": int(ok[f]) for f in FIELDS}, "reasons": " | ".join(rec["reasons"]),
                     "error": rec.get("error") or ""})

    def acc(field: str, kinds=None) -> tuple[int, int]:
        sel = [r for r in rows if kinds is None or (r["kind"] == "digital") == (kinds == "digital")]
        return sum(r[f"ok_{field}"] for r in sel), len(sel)

    secs = [r["seconds"] for r in rows]
    n = len(rows)
    flagged = [r for r in rows if r["status"] in ("needs_review", "failed")]
    wrong_rows = [r for r in rows if int(r["wrong_total"])]
    caught = sum(r["status"] in ("needs_review", "failed") for r in wrong_rows)
    failed = [r for r in rows if r["status"] == "failed"]

    L = []
    L.append(f"# InvoiceAI evaluation ({'ORACLE: AI replaced by the true answers' if a.oracle else 'LIVE: ' + MODEL})")
    L.append(f"\nFiles: {n} ({sum(r['kind']=='digital' for r in rows)} digital, "
             f"{sum(r['kind']!='digital' for r in rows)} scans), wrong totals planted: {len(wrong_rows)}\n")
    if a.oracle:
        L.append("> Oracle mode: field accuracy is 100% by construction, so it is NOT reported as a result.\n"
                 "> What is real here: reading speed, OCR quality, and whether the flag rules behave.\n")
    else:
        L.append("## Accuracy per field\n\n| Field | All | Digital | Scans | Target |\n|---|---|---|---|---|")
        for f in FIELDS:
            t, d, s = acc(f), acc(f, "digital"), acc(f, "scan")
            tag = ("PASS" if t[0] / t[1] >= TARGET_ACCURACY else "MISS") if f in KEY_FIELDS else "info"
            L.append(f"| {f}{' (key)' if f in KEY_FIELDS else ''} | {pct(*t)} | {pct(*d)} | {pct(*s)} | {tag} |")
        allkey = sum(all(r[f'ok_{f}'] for f in KEY_FIELDS) for r in rows)
        L.append(f"\nAll 4 key fields right on the same invoice: {pct(allkey, n)}\n")
    L.append("## Speed\n")
    L.append(f"- Average seconds per invoice: **{statistics.mean(secs):.2f}s** "
             f"(median {statistics.median(secs):.2f}s, slowest {max(secs):.2f}s) "
             f"[target < {TARGET_SECONDS:.0f}s: {'PASS' if statistics.mean(secs) < TARGET_SECONDS else 'MISS'}]")
    for kind, name in (("digital", "digital PDFs"), ("scan", "scans")):
        ss = [r["seconds"] for r in rows if (r["kind"] == "digital") == (kind == "digital")]
        if ss:
            L.append(f"- {name}: {statistics.mean(ss):.2f}s average")
    L.append(f"- Wall-clock for the whole run: {wall:.0f}s with {a.workers} worker(s)\n")
    L.append("## Flags\n")
    L.append(f"- Flagged (needs review or failed): **{len(flagged)}** of {n}")
    L.append(f"- Planted wrong totals caught: **{caught} of {len(wrong_rows)}**")
    L.append(f"- Files that could not be read at all: {len(failed)}")
    L.append(f"- False alarms (flagged but everything was actually right): {len(false_alarms)}")
    L.append(f"- **Silent errors (wrong value, NOT flagged): {len(silent)}** "
             f"[target 0: {'PASS' if not silent else 'MISS'}]\n")
    if silent:
        L.append("Silent errors:\n")
        L += [f"- {f}: wrong {', '.join(w)}" for f, w in silent]
        L.append("")
    if false_alarms:
        L.append("False alarms (first reasons):\n")
        L += [f"- {f}: {' / '.join(r)}" for f, r in false_alarms[:15]]
        L.append("")
    if failed:
        L.append("Failed files:\n")
        L += [f"- {r['file']}: {r['error']}" for r in failed[:15]]
        L.append("")
    report = "\n".join(L)
    print("\n" + report)

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    stem = "oracle" if a.oracle else "live"
    (out / f"report_{stem}.md").write_text(report, encoding="utf-8")
    with open(out / f"results_{stem}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"Saved: {out / f'report_{stem}.md'} and {out / f'results_{stem}.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
