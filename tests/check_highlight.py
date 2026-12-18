"""How often can we draw a box around the right value? Uses the true labels, so no API key is needed.

    python tests/check_highlight.py [--save N]     (--save N writes N annotated pages to tests/results/highlights/)
"""
import argparse
import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from invoiceai import highlight  # noqa: E402

FIELDS = ["vendor", "invoice_number", "invoice_date", "subtotal", "tax", "total"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", type=int, default=0)
    ap.add_argument("--data", default=str(ROOT / "tests" / "data"))
    args = ap.parse_args()
    data = Path(args.data)
    rows = list(csv.DictReader(open(data / "labels.csv", encoding="utf-8")))
    hit = defaultdict(lambda: [0, 0])          # (kind, field) -> [found, total]
    secs = defaultdict(list)
    saved = 0
    for r in rows:
        path = data / "invoices" / r["file"]
        kind = "digital" if r["kind"] == "digital" else "scan"
        t0 = time.perf_counter()
        pages = highlight.load_pages(path.read_bytes(), path.name)
        flagged = {}
        for f in FIELDS:
            v = r.get(f)
            if v not in (None, ""):
                flagged[f] = float(v) if f in highlight.MONEY else v
        _, located, _ = highlight.annotate(pages, flagged)
        secs[kind].append(time.perf_counter() - t0)
        for f in flagged:
            hit[(kind, f)][1] += 1
            hit[(kind, f)][0] += highlight.FIELD_LABELS[f] in located
        if saved < args.save:
            out = ROOT / "tests" / "results" / "highlights"
            out.mkdir(parents=True, exist_ok=True)
            pngs, _, _ = highlight.annotate(pages, flagged)
            (out / f"{path.stem}.png").write_bytes(pngs[0])
            saved += 1
    print(f"{'field':<16}{'digital':>12}{'scans':>12}")
    for f in FIELDS:
        cells = []
        for kind in ("digital", "scan"):
            n, tot = hit[(kind, f)]
            cells.append(f"{n}/{tot} ({100 * n / tot:.0f}%)" if tot else "-")
        print(f"{f:<16}{cells[0]:>12}{cells[1]:>12}")
    for kind in ("digital", "scan"):
        if secs[kind]:
            print(f"avg seconds per file ({kind}): {sum(secs[kind]) / len(secs[kind]):.2f}")


if __name__ == "__main__":
    main()
