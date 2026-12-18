"""Builds docs/InvoiceAI_Documentation.pdf.   Run:  python docs\\make_docs.py   (needs docs/requirements.txt)

The page helpers and the cover live here; the chapters live in web_chapters.py.
Facts here (limits, rules, file names) were taken from the code; update them if the code changes.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents


def _fonts() -> tuple[str, str]:
    """Arial on Windows, DejaVu on Linux, else the built-in Helvetica."""
    for regular, bold in [("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
                          ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]:
        if Path(regular).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("DocReg", regular))
            pdfmetrics.registerFont(TTFont("DocBold", bold))
            return "DocReg", "DocBold"
    return "Helvetica", "Helvetica-Bold"


REG, BOLD = _fonts()
# The web app's own colours (web/src/app/globals.css): warm ink, stone, sand.
INK, GREY, RULE = colors.HexColor("#1C1B17"), colors.HexColor("#5F5E58"), colors.HexColor("#E5E4DF")
PETROL, MIST = colors.HexColor("#1C1B17"), colors.HexColor("#F4F3EF")
OUT = ROOT / "docs" / "InvoiceAI_Documentation.pdf"
IMG = ROOT / "docs" / "img"          # screenshots and sample pictures (see docs/shoot_screens.mjs)


def st(name, **kw):
    base = dict(fontName=REG, fontSize=10, leading=14.5, textColor=INK, alignment=TA_LEFT)
    base.update(kw)
    return ParagraphStyle(name, **base)


BODY = st("body", spaceAfter=6)
H1 = st("h1", fontName=BOLD, fontSize=18, leading=22, textColor=PETROL, spaceBefore=4, spaceAfter=8)
H2 = st("h2", fontName=BOLD, fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=4)
H3 = st("h3", fontName=BOLD, fontSize=10.5, leading=14, spaceBefore=6, spaceAfter=2, textColor=GREY)
BUL = st("bul", leftIndent=14, bulletIndent=3, spaceAfter=2.5)
NOTE = st("note", fontSize=9.5, leading=13.5, textColor=INK, backColor=MIST, borderPadding=(6, 8, 6, 8), spaceBefore=4, spaceAfter=10)
CODE = ParagraphStyle("code", fontName="Courier", fontSize=8.4, leading=11, textColor=INK, backColor=MIST,
                      borderPadding=(5, 6, 5, 6), spaceBefore=3, spaceAfter=9, leftIndent=2)
CELL = st("cell", fontSize=9, leading=12)
CELLB = st("cellb", fontSize=9, leading=12, fontName=BOLD)

story: list = []


class Doc(SimpleDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "part"):
            level = 0 if f.style.name == "part" else 1
            key = f"h{self.page}-{abs(hash(f.getPlainText()))}"
            self.canv.bookmarkPage(key)
            self.notify("TOCEntry", (level, f.getPlainText(), self.page, key))


_chapter = [0]


def h1(t, newpage=True):
    """Chapters number themselves, so inserting one never needs the others renamed."""
    _chapter[0] += 1
    if newpage:
        story.append(PageBreak())
    story.append(Paragraph(escape(f"{_chapter[0]}. {t}"), H1))


PART = st("part", fontName=BOLD, fontSize=26, leading=32, textColor=INK, spaceBefore=60 * mm, spaceAfter=8)


def part(t, intro):
    """A part divider page. It is listed in the contents above its chapters."""
    story.append(PageBreak())
    story.append(Paragraph(escape(t), PART))
    story.append(Paragraph(intro, st("partintro", fontSize=11.5, leading=17, textColor=GREY)))


def img(name, width_mm, caption=None):
    """A picture from docs/img, scaled to width_mm, with an optional caption under it."""
    path = IMG / name
    w, h = PILImage.open(path).size
    pic = Image(str(path), width=width_mm * mm, height=width_mm * mm * h / w)
    pic.hAlign = "LEFT"
    parts = [pic]
    if caption:
        parts.append(Paragraph(caption, st("cap", fontSize=8.5, leading=11.5, textColor=GREY, spaceBefore=3)))
    parts.append(Spacer(1, 8))
    story.append(KeepTogether(parts))


def img_row(items, height_mm):
    """Pictures side by side at the same height: [(file, caption), ...]."""
    cells = []
    for name, cap in items:
        w, h = PILImage.open(IMG / name).size
        pic = Image(str(IMG / name), width=height_mm * mm * w / h, height=height_mm * mm)
        cells.append([pic, Paragraph(cap, st("cap2", fontSize=8.5, leading=11.5, textColor=GREY, spaceBefore=3))])
    t = Table([cells], hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 10)]))
    story.append(t)
    story.append(Spacer(1, 8))


def h2(t, keep_mm=0):
    """keep_mm: start a new page unless this much room is left, so a heading is never left alone at the bottom."""
    if keep_mm:
        story.append(CondPageBreak(keep_mm * mm))
    story.append(Paragraph(escape(t), H2))
def h3(t): story.append(Paragraph(escape(t), H3))
def p(t): story.append(Paragraph(t, BODY))          # t may hold <b>, <i>, <font> tags
def note(t): story.append(Paragraph(t, NOTE))


def bullets(items):
    for it in items:
        story.append(Paragraph(it, BUL, bulletText="\u2022"))
    story.append(Spacer(1, 4))


def code(t): story.append(Preformatted(t.strip("\n"), CODE))


def fn(name):
    return f"<font name='Courier' size='8.5'>{escape(name)}</font>"


def ref(title, intro, rows):
    """A function reference table: (signature, what it does)."""
    h2(title)
    if intro:
        p(intro)
    table([["Function or class", "What it does"]] + [[fn(a), b] for a, b in rows], [56, 118])


def table(rows, widths, header=True):
    data = [[Paragraph(c if isinstance(c, str) else str(c), CELLB if (header and i == 0) else CELL) for c in r]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), MIST), ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK)]
    t.setStyle(TableStyle(style))
    story.append(t)
    story.append(Spacer(1, 8))


# ======================================================================================
# Cover
# ======================================================================================
story += [Spacer(1, 55 * mm),
          Paragraph("InvoiceAI", st("cover", fontName=BOLD, fontSize=40, leading=46, textColor=PETROL)),
          Paragraph("Complete project guide: setup, use, samples, design and code",
                    st("cover2", fontSize=16, leading=22, textColor=INK, spaceBefore=4)),
          Spacer(1, 10 * mm),
          Paragraph("A web app that reads invoices and receipts (PDF, JPG, PNG) with an AI model, checks the numbers with "
                    "plain code, and sends anything that looks wrong to a person to review.",
                    st("cover3", fontSize=11, leading=16, textColor=GREY)),
          Spacer(1, 4 * mm),
          Paragraph("Built with Next.js. Gemini reads the file, Groq takes over if Gemini fails. A review screen with "
                    "confidence badges, an invoice table, a spending dashboard, and a design based on a real finance website.",
                    st("cover3b", fontSize=10.5, leading=15, textColor=GREY)),
          Spacer(1, 62 * mm),
          Paragraph(f"Version of {date.today():%d %B %Y}", st("cover4", textColor=GREY)),
          Paragraph("Demo only. Do not upload real invoices: files are sent to Google's Gemini API (and to Groq as a backup).",
                    st("cover5", textColor=colors.HexColor("#8A5300")))]
story.append(PageBreak())
story.append(Paragraph("Contents", st("tochead", fontName=BOLD, fontSize=18, leading=22, textColor=PETROL, spaceAfter=10)))
toc = TableOfContents()
toc.levelStyles = [st("toc0", fontName=BOLD, fontSize=11.5, leading=22, leftIndent=0, spaceBefore=6),
                   st("toc1", fontSize=10.5, leading=17, leftIndent=12)]
story.append(toc)

# ======================================================================================

# ======================================================================================
h1("The project at a glance")
p("InvoiceAI is a demo project about one job: turning invoices and receipts into clean, checked data without typing them "
  "in by hand. An AI model reads each file. Plain code then checks the maths, the dates and duplicates, because an AI can be "
  "confidently wrong. Anything doubtful is explained in one plain sentence and waits for a person.")
table([["", "InvoiceAI"],
       ["Folder", "web/ (the app), docs/ (this guide)"],
       ["Language", "TypeScript (Node 20 or newer)"],
       ["Built with", "Next.js 16, React 19, Tailwind 4, shadcn/ui, Recharts, Zod"],
       ["AI", "Gemini reads the file itself; Groq takes over if Gemini fails"],
       ["Checks", "Line items = subtotal, subtotal + tax = total, missing fields, real dates, duplicates"],
       ["Review", "Invoice preview next to a form with a confidence badge per field"],
       ["Output", "CSV and JSON, plus a spending dashboard"],
       ["Extras", "Time-saved counter, dark mode, phone layout, mock QuickBooks button"],
       ["Data kept", "Browser localStorage (stays until you delete it)"],
       ["Runs at", "http://localhost:3000"],
       ["Free hosting", "Vercel"]], [30, 144])
h2("What is in the folder")
code("""web/                       the Next.js web app
  src/app/                 the pages and the /api/extract route
  src/lib/                 AI call, checks, storage, samples, export
  src/components/          header, badges, charts and other parts
  public/samples/          the 4 sample invoices and their pictures
  scripts/make_samples.py  draws those sample files
  README.md                short web-app readme
  DEMO_SCRIPT.md           a 2-minute demo script
  .env.example             settings template (copy to .env.local)
docs/                      this guide: make_docs.py and web_chapters.py
                           build it, img/ holds its pictures,
                           shoot_screens.mjs retakes the screenshots
README.md, LICENSE         project readme and MIT license
web/node_modules/          installed libraries (made by npm install)""")
note("<b>This is a demo.</b> Files are sent to an outside AI service to be read. Do not upload real invoices. "
     "API keys live only in <font name='Courier'>web/.env.local</font> (git-ignored) or in Vercel's Environment Variables.")

# ======================================================================================
import web_chapters  # noqa: E402  (the chapters live in their own file; they use the helpers above)

web_chapters.build(sys.modules[__name__])

part("Reference", "Words used in this guide, and the commands on one page.")
h1("Glossary")
table([["Term", "Meaning"],
       ["Next.js", "The React framework the app is built on. It serves the pages and runs the /api/extract route on the server."],
       ["Gemini", "Google's AI model. It reads the invoice file and fills in the fields."],
       ["Multimodal", "An AI model that can look at files and pictures directly, not only text."],
       ["Groq", "A fast AI service used as the backup when Gemini fails."],
       ["HTTP 429", "\"Too many requests\": the answer a service gives when a rate or daily limit is reached."],
       ["Schema", "The fixed list of fields the model must fill, with types."],
       ["Null", "\"No value\". The model must use it instead of guessing."],
       ["Zod", "A TypeScript library that checks data has the right shape and types."],
       ["localStorage", "A small store each website gets inside each browser. The app keeps its invoices there."],
       ["Confidence", "The AI's own 0 to 1 estimate that it read a field correctly. Shown as High, Medium or Low."],
       ["Formula injection", "Text such as =HYPERLINK(...) that a spreadsheet would run as a formula. The export neutralises it."],
       ["Vercel", "A hosting service with a free tier, made by the creators of Next.js."],
       ["Design token", "A named value such as --brand or --ink that the whole design reads, so one change updates every page."]], [36, 138])

# ======================================================================================
h1("Quick reference (one page)")
h2("Set up and run")
code(r"""cd web
npm install
copy .env.example .env.local    # then put your key(s) in .env.local
npm run dev                     # http://localhost:3000""")
h2("Check before you push")
code(r"""npm run typecheck
npm run lint
npm run build""")
h2("This guide and the samples (Python)")
code(r"""python -m pip install -r docs\requirements.txt
python docs\make_docs.py
python web\scripts\make_samples.py
# new screenshots (web app running): give a browser and an output folder
node docs\shoot_screens.mjs "<path to msedge.exe>" <folder>""")
h2("Remember")
bullets(["Keys go in web/.env.local or Vercel's Environment Variables only. Never in code, never in chat.",
         "Demo only: files go to Google's Gemini API, and to Groq if Gemini fails.",
         "Try a sample works with no key at all.",
         "Anything flagged needs a person. The reason is written next to the field.",
         "Invoices stay in this browser until deleted. Export to keep a copy.",
         "The free Gemini key allows only a small number of requests a day."])

# ======================================================================================
def footer(canvas, doc):
    if doc.page > 1:
        canvas.saveState()
        canvas.setFont(REG, 8)
        canvas.setFillColor(GREY)
        canvas.drawString(20 * mm, 11 * mm, "InvoiceAI documentation")
        canvas.drawRightString(A4[0] - 20 * mm, 11 * mm, f"Page {doc.page}")
        canvas.restoreState()


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    doc = Doc(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
              title="InvoiceAI documentation", author="InvoiceAI")
    doc.multiBuild(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", OUT, f"({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
