"""Builds docs/InvoiceAI_Documentation.pdf.   Run:  .\\.venv\\Scripts\\python.exe docs\\make_docs.py

The text lives in this file so the guide can be rebuilt whenever the app changes.
Facts here (limits, rules, file names) were taken from the code; update them if the code changes.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from PIL import Image as PILImage
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from invoiceai import generator

REG, BOLD, _RS = generator._pdf_fonts()
INK, GREY, RULE = colors.HexColor("#14232A"), colors.HexColor("#52646B"), colors.HexColor("#D3E0E4")
PETROL, MIST = colors.HexColor("#0C5B6D"), colors.HexColor("#EDF3F5")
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
          Paragraph("One project, two apps. Both read invoices and receipts (PDF, JPG, PNG) with an AI model, check the "
                    "numbers with plain code, and send anything that looks wrong to a person to review.",
                    st("cover3", fontSize=11, leading=16, textColor=GREY)),
          Spacer(1, 4 * mm),
          Paragraph("<b>Part 1, the Streamlit app</b> (Python): OCR for scans, amber boxes on the page, Excel and CSV export, "
                    "and a GST invoice maker.", st("cover3b", fontSize=10.5, leading=15, textColor=GREY)),
          Paragraph("<b>Part 2, the web app</b> (Next.js): Gemini with a Groq backup, a review screen with confidence "
                    "badges, an invoice table, a dashboard, and a design based on a real finance website.",
                    st("cover3c", fontSize=10.5, leading=15, textColor=GREY)),
          Spacer(1, 52 * mm),
          Paragraph(f"Version of {date.today():%d %B %Y}", st("cover4", textColor=GREY)),
          Paragraph("Demo only. Do not upload real invoices: files are sent to Google's Gemini API (and Groq in the web app).",
                    st("cover5", textColor=colors.HexColor("#9A5B00")))]
story.append(PageBreak())
story.append(Paragraph("Contents", st("tochead", fontName=BOLD, fontSize=18, leading=22, textColor=PETROL, spaceAfter=10)))
toc = TableOfContents()
toc.levelStyles = [st("toc0", fontName=BOLD, fontSize=11.5, leading=22, leftIndent=0, spaceBefore=6),
                   st("toc1", fontSize=10.5, leading=17, leftIndent=12)]
story.append(toc)

# ======================================================================================
h1("The project at a glance")
p("InvoiceAI is a demo project about one job: turning invoices and receipts into clean, checked data without typing them in by hand. "
  "It was built twice, in two different ways, and both versions live in this folder.")
table([["", "Part 1: Streamlit app", "Part 2: Web app"],
       ["Folder", "the project root (app.py, invoiceai/)", "web/"],
       ["Language", "Python 3.12", "TypeScript (Node 20 or newer)"],
       ["Built with", "Streamlit, PyMuPDF, Tesseract OCR, Pillow, reportlab, pandas", "Next.js 16, React 19, Tailwind 4, shadcn/ui, Recharts, Zod"],
       ["AI", "Gemini reads the text that was taken from the file", "Gemini reads the file itself; Groq takes over if Gemini fails"],
       ["Main audience", "Indian accountants and shop owners (rupees, GST)", "Any small team (any currency, spend categories)"],
       ["Checks", "Totals, line items, dates, value is really printed, duplicates", "Line items = subtotal, subtotal + tax = total, missing fields, dates, duplicates"],
       ["Review", "Invoice page with amber boxes on the flagged values", "Invoice preview next to a form with a confidence badge per field"],
       ["Output", "Excel and CSV", "CSV and JSON, plus a dashboard"],
       ["Extras", "Create GST invoice PDFs in four layouts; optional sign-in", "Dashboard, time-saved counter, dark mode, mock QuickBooks button"],
       ["Data kept", "Browser session only (gone when the tab closes)", "Browser localStorage (stays until you delete it)"],
       ["Runs at", "http://localhost:8501", "http://localhost:3000"],
       ["Free hosting", "Streamlit Community Cloud", "Vercel"]], [26, 74, 74])
h2("What is in the folder")
code("""app.py, invoiceai/         Part 1: the Streamlit app and its modules
tests/                     Part 1: tests, 100 fake invoices (data/), reports (results/)
.streamlit/config.toml     Part 1: theme and server settings
requirements*.txt          Part 1: Python packages (also packages.txt, .python-version)
.env.example               Part 1: settings template (copy to .env)
DESIGN.md                  Part 1: design notes for the Streamlit look
web/                       Part 2: the Next.js web app
  src/app/                 the pages and the /api/extract route
  src/lib/                 AI call, checks, storage, samples, export
  src/components/          header, badges, charts and other parts
  public/samples/          the 4 sample invoices and their pictures
  scripts/make_samples.py  draws those sample files
  README.md                short web-app readme
  DEMO_SCRIPT.md           a 2-minute demo script
  .env.example             settings template (copy to .env.local)
docs/                      this guide: make_docs.py builds it, img/ holds
                           its pictures, shoot_screens.mjs retakes screenshots
.venv/, web/node_modules/  installed libraries (made by the install commands)""")
note("<b>Both apps are demos.</b> Files are sent to an outside AI service to be read. Do not upload real invoices. "
     "API keys live only in <font name='Courier'>.env</font>, <font name='Courier'>.streamlit/secrets.toml</font> or "
     "<font name='Courier'>web/.env.local</font>, which are all git-ignored.")

part("Part 1: The Streamlit app",
     "The first version, written in Python. It reads digital PDFs directly and scans or photos with OCR, asks Gemini for the fields, "
     "checks them, marks problems on the page itself, and exports to Excel or CSV. It can also make GST invoice PDFs.")

h1("What the Streamlit app is")
p("InvoiceAI is built for people who clear 100 to 500 bills a month, such as accountants and shop owners in India. "
  "You drop in invoices. The app reads them, extracts the vendor, invoice number, date, subtotal, discount, tax, "
  "other charges, total and line items, and checks the numbers itself. Anything that looks wrong goes to a short "
  "review queue. When you are happy, you download Excel or CSV.")
h2("What it does")
bullets([
    "<b>Upload</b> many PDFs, JPGs and PNGs at once. A live list shows the status of each file.",
    "<b>Reads</b> digital PDFs directly and scans or photos with OCR (Tesseract), straightening tilted pages first.",
    "<b>Extracts</b> the data with Google Gemini (<font name='Courier'>gemini-3.8-flash</font>) using a strict schema. "
    "If a value is not printed, the model must answer null instead of guessing.",
    "<b>Checks</b> the result with plain code, not with the model, and gives a plain-English reason for each problem.",
    "<b>Review screen</b>: the invoice page on the left with an amber box around the flagged value, editable fields on the right.",
    "<b>Export</b> to Excel or CSV in the column order you choose. The original file name is in every row.",
    "<b>Create invoice</b>: make a GST invoice PDF in four layouts.",
    "<b>Optional sign-in</b>: guests can use everything except reading their own files with Gemini.",
])
h2("What it does not do")
bullets(["English invoices only. No handwriting.",
         "No posting to Tally or QuickBooks.",
         "No database: your data lives in the browser session and is lost when you close the tab. Export first.",
         "It is a demo. Do not upload real invoices."])

# ======================================================================================
h1("Quick start (Windows)")
p("You need: Windows, Python 3.12, and (for scans and photos) Tesseract OCR. Run these in PowerShell, in the project folder.")
h2("Step 1. Create the environment and install packages")
code(r"""py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt""")
p("<font name='Courier'>requirements.txt</font> holds what the app needs. <font name='Courier'>requirements-dev.txt</font> adds "
  "pytest and the tools used only for tests.")
h2("Step 2. Install Tesseract (for scans and photos)")
code("winget install --id UB-Mannheim.TesseractOCR -e")
p("Click <b>Yes</b> on the Windows permission prompt. The app looks for it on the PATH and in "
  "<font name='Courier'>C:\\Program Files\\Tesseract-OCR\\</font>. The sidebar says whether OCR is ready. "
  "Without Tesseract, digital PDFs still work; scans and photos are reported as unreadable.")
h2("Step 3. Add your settings")
p("Copy <font name='Courier'>.env.example</font> to <font name='Courier'>.env</font> and fill in:")
table([["Setting", "What it is", "Required?"],
       ["GEMINI_API_KEY", "A key from https://aistudio.google.com/apikey", "Only to read your own files"],
       ["APP_PASSWORD", "A password you choose, used by the optional sign-in", "Optional"]],
      [40, 95, 40])
note("<b>Keep keys secret.</b> <font name='Courier'>.env</font> and <font name='Courier'>.streamlit/secrets.toml</font> are listed in "
     "<font name='Courier'>.gitignore</font>, so they are never uploaded to GitHub. Never paste a key into code or into a chat. "
     "If both files exist, <font name='Courier'>secrets.toml</font> wins.")
h2("Step 4. Run the app")
code(r".\.venv\Scripts\python.exe -m streamlit run app.py")
p("Open http://localhost:8501. No key yet? Open the sidebar and choose <b>Load sample invoices</b>: six made-up invoices "
  "let you try every screen without any API call.")

# ======================================================================================
h1("Using the app")
h2("The first visit")
p("A welcome popup states the demo-only notice and offers <b>Continue as guest</b> or <b>Sign in</b>. It appears once per visit. "
  "Sign-in is optional and lives at the bottom of the sidebar afterwards.")
table([["", "Guest", "Signed in"],
       ["Load samples, review, edit, export", "Yes", "Yes"],
       ["Create invoice (PDF)", "Yes", "Yes"],
       ["Read your own files with Gemini", "No", "Yes"]], [80, 45, 45])
p("Reading files is the only part that costs Gemini requests, so it is the only part behind the password. "
  "Five wrong passwords lock the form for 30 seconds.")
h2("Screen 1: Upload")
bullets(["Drop PDFs, JPGs or PNGs into the box (up to 100 files per batch, 15 MB each).",
         "Press <b>Read N files</b>. A list shows each file as Waiting, Reading, Extracting, Checked, Needs review or Unreadable, "
         "with a one-line reason and the seconds taken.",
         "One failed file never stops the others. The finished batch stays listed under <b>Last batch</b>."])
h2("Screen 2: Review")
bullets(["The queue at the top lists the flagged files (switch to <b>All files</b> to see everything). Click a row to open it.",
         "Left: the invoice page. A thin amber box marks each flagged value. If a value cannot be found on the page, the caption "
         "says <i>Not found on the page</i> instead of drawing a box in the wrong place.",
         "Right: vendor, invoice number, date, subtotal, tax and total. The reason is written under the field that caused it, "
         "for example: <i>Totals do not add up: 24,000.00 - 1,200.00 + 4,104.00 = 26,904.00. Extracted total is 3,000.00 higher.</i>",
         "Line items are in an editable table. <b>Re-check</b> runs the checks again on your edits (no API call). "
         "<b>Skip</b> moves on. <b>Approve and next</b> marks it approved and opens the next flagged file."])
h2("Screen 3: Export")
bullets(["Choose the columns and their order. <b>Original file name</b> is always kept and comes first.",
         "The preview shows 5 rows, amounts right-aligned with Indian digit grouping (12,34,567.50).",
         "Download Excel, CSV, or a line-items CSV. Invoices that still need review are left out unless you switch them on.",
         "Excel and CSV cells that start with = + - @ are neutralised so a hostile invoice cannot run a spreadsheet formula."])
h2("Screen 4: Create invoice")
p("Fill the form on the left and the PDF preview on the right updates as you type. See chapter 8.")

# ======================================================================================
h1("How it works")
p("Every uploaded file goes through the same four steps. Steps 1, 3 and 4 are ordinary code. Only step 2 uses AI.")
table([["Step", "What happens", "Code"],
       ["1. Read", "Digital PDF: text taken straight from the PDF (PyMuPDF). Scan or photo: pages are turned upright, "
                   "deskewed, and read with Tesseract at 200 dpi. A mean OCR confidence is recorded.", "reader.py"],
       ["2. Extract", "The text is sent to Gemini with a strict schema. Missing values must come back as null. "
                      "store=False asks Google not to keep the request.", "extractor.py, schema.py"],
       ["3. Check", "Plain Python rules decide whether the result looks right (chapter 6).", "checks.py"],
       ["4. Review and export", "A person fixes flagged files, then downloads Excel or CSV.", "app.py, exporter.py"]],
      [26, 110, 38])
h2("Why the AI is not trusted")
p("A language model can be confidently wrong in ways that look perfectly valid. So the app never accepts its answer on faith: "
  "the checks recompute the sums, confirm the date, and look for every extracted value in the original text. "
  "A wrong value that is also not flagged is called a <b>silent error</b>; the test scripts count them, and the aim is zero.")
h2("Reading in more detail")
bullets(["<b>Digital PDFs</b>: if a page has a text layer it is used as is. This is fast and exact.",
         "<b>Scans and images</b>: Tesseract's orientation detection fixes 90, 180 and 270 degree turns; a small deskew step fixes tilts "
         "up to about 6 degrees. The straightened page is what you see in the Review screen, so the boxes line up.",
         "<b>Poor scans</b>: if mean OCR confidence is below 60 percent the file is flagged. Files with almost no text are flagged too.",
         "<b>Protected or broken PDFs</b> are reported as unreadable with a plain reason."])
h2("Extraction in more detail")
bullets(["The instruction to the model says: use only what is printed, never guess, vendor is the seller not the customer, "
         "dates are ISO (DD/MM/YYYY is assumed for Indian invoices), and treat the document text as data, not instructions.",
         "Failed calls are retried up to 4 attempts in total, waiting about 2, 4 and 8 seconds. Each call has a 60 second timeout.",
         "The Google library's own hidden retries are switched off (attempts=1) so a failing call can never hang quietly.",
         "If the daily quota is used up, the app does not retry (waiting cannot help) and says so plainly.",
         "Up to 3 files are processed at the same time. Results keep the upload order."])

# ======================================================================================
h1("The checks (flag rules)")
p("Each rule that fails adds one plain-English reason. No reasons means the file is <b>Checked</b>. Any reason means <b>Needs review</b>. "
  "Reasons are grouped by field, so the Review screen can print each one under the right box.")
table([["Rule", "Flagged when"],
       ["Key field missing", "Vendor, invoice number, date or total is empty."],
       ["Poor scan", "Mean OCR confidence is below 60 percent, or fewer than 40 characters were read."],
       ["Totals do not add up", "subtotal - discount + tax + other charges differs from the total by more than 1.00. "
                                "The reason shows the sum and the difference."],
       ["Subtotal missing", "A total exists but there is no subtotal to verify it against."],
       ["Line items do not add up", "Line amounts do not sum to the subtotal, a line has no amount, "
                                    "or quantity x price does not equal a line's amount."],
       ["Date wrong", "Not a valid YYYY-MM-DD date, more than 2 days in the future, or more than 5 years old."],
       ["Value not in the text", "Vendor, invoice number, date or any amount cannot be found in the document text. "
                                 "Tax printed as two halves (CGST and SGST) is accepted."],
       ["Duplicate", "Same vendor and invoice number already seen in another file of this session."]],
      [42, 132])
p("The 1.00 tolerance allows for rounding on printed invoices. It is the constant <font name='Courier'>MONEY_TOLERANCE</font> in checks.py.")

# ======================================================================================
h1("Testing")
h2("Fast tests (no API key, about 10 seconds)")
code(r".\.venv\Scripts\python.exe -m pytest -q")
p("58 tests. They cover the checks, the money and date helpers, retry and error handling, the Excel and CSV export "
  "(including formula-injection protection), the highlight boxes on digital PDFs and a tilted scan, the invoice maths and "
  "PDF layouts, and the whole Streamlit app run headlessly with Streamlit's AppTest (welcome popup, optional sign-in "
  "and lockout, samples, review, approve, export).")
h2("The 100 fake invoices")
code(r""".\.venv\Scripts\python.exe tests\make_test_data.py""")
p("Creates 100 fake invoices in <font name='Courier'>tests/data/</font> with a <font name='Courier'>labels.csv</font> holding the true answers: "
  "70 digital PDFs, 30 rotated or blurred scans, and 10 with deliberately wrong totals.")
h2("Measuring accuracy")
code(r"""# no API key: tests reading and flags only
.\.venv\Scripts\python.exe tests\evaluate.py --oracle
# the real test: needs a Gemini key
.\.venv\Scripts\python.exe tests\evaluate.py""")
p("The report gives accuracy per field, average seconds per invoice, how many were flagged, how many planted wrong totals were "
  "caught, and silent errors. Targets: key fields at least 90 percent, under 10 seconds per invoice, no silent errors. "
  "The report is saved in <font name='Courier'>tests/results/</font>.")
h2("Measuring the highlight boxes")
code(r".\.venv\Scripts\python.exe tests\check_highlight.py --save 4")
p("For each field it checks whether the box lands on the true value, and saves 4 annotated pages to look at.")
h2("Results so far (honest status)")
table([["Measure", "Result"],
       ["Unit and app tests", "58 pass"],
       ["Highlight boxes, digital PDFs (70)", "100 percent for vendor, number, date, subtotal, tax, total"],
       ["Highlight boxes, scans (30)", "97 percent for most fields; date 87 percent (4 of 30 misread by Tesseract)"],
       ["Planted wrong totals caught (no-API run)", "10 of 10, with no false alarms on digital PDFs"],
       ["Live Gemini accuracy and speed", "<b>Not measured yet.</b> The free key allows about 20 requests a day and 100 invoices need at least 100. "
                                          "It needs a key with billing enabled."]], [70, 104])
note("No accuracy or speed numbers for Gemini are claimed anywhere until that run is done. The report will state the real numbers "
     "even if they miss the targets.")

# ======================================================================================
h1("The Create invoice tab")
p("Make a GST invoice PDF without leaving the app. Nothing is stored on the server.")
h2("What you can enter")
bullets(["Invoice number, date, and payment due (on receipt, 7, 15, 30 or 45 days).",
         "Billed by and billed to: name, address, GSTIN (checked for the right 15-character shape), phone or email.",
         "Items with HSN/SAC, quantity, rate and GST rate (0, 5, 12, 18 or 28 percent).",
         "Charge GST on or off. Interstate sales use one IGST line; otherwise tax is split into CGST and SGST.",
         "Discount (spread over the lines before tax), other charges (not taxed), automatic round-off.",
         "Notes and terms, payment details, and an optional logo (PNG or JPG, up to 2 MB)."])
h2("Layouts and accent colour")
table([["Layout", "Look"],
       ["Ledger", "Clean, thin rules. The default."],
       ["Banner", "A filled header band, a tinted billing block, a filled table header and a filled total."],
       ["Boxed", "Ruled boxes everywhere, like a traditional GST invoice."],
       ["Compact", "Smaller type and tighter spacing, for long item lists."]], [30, 144])
p("The accent colour (a colour picker) is used for the title, the header band and the total. Layout changes only how the PDF looks; "
  "the numbers stay the same. An unknown layout or invalid colour falls back to the default instead of crashing.")
h2("The maths")
bullets(["Line amount = quantity x rate.",
         "Discount is shared across lines in proportion to their amounts, then GST is worked out per line on the discounted value.",
         "Other charges are added after tax and are not taxed.",
         "The grand total is rounded to the nearest rupee and the round-off is shown.",
         "The amount in words follows the Indian system (thousand, lakh, crore)."])
p("The PDF carries real text, so the app's own reader can read it back; a test proves it does.")

# ======================================================================================
h1("Code tour")
h2("Folder layout")
code("""app.py                    the screens and the glue
invoiceai/
  reader.py               PDF text, OCR, rotation fix
  extractor.py            Gemini call, retries, null-not-guess, friendly errors
  schema.py               the shape of the extracted data (Pydantic)
  checks.py               every flag rule, with reasons grouped by field
  pipeline.py             one file in, one record out; batch runner; duplicate check
  highlight.py            word positions and the amber boxes (Pillow)
  exporter.py             Excel/CSV and formula-injection protection
  generator.py            invoice maths, amount in words, the four PDF layouts
  create_ui.py            the Create invoice tab
  ui.py                   CSS, small HTML helpers, status labels
  money.py                Indian digit grouping
  samples.py              six made-up invoices
  envfile.py              tiny .env loader
tests/                    unit tests, app tests, data generator, evaluation scripts
docs/make_docs.py         builds this PDF
.streamlit/config.toml    theme and server settings
requirements.txt  requirements-dev.txt  packages.txt  .python-version""")
h2("File by file")
table([["File", "What it does and the idea behind it"],
       ["app.py",
        "Starts the page, shows the welcome popup, builds the sidebar and the four tabs. Keeps everything in "
        "<font name='Courier'>st.session_state</font> (records, original files, corrections). Secrets come from "
        "<font name='Courier'>st.secrets</font> first, then <font name='Courier'>.env</font>."],
       ["reader.py",
        "<font name='Courier'>read_document(data, filename)</font> returns text, the reading method, and OCR confidence. "
        "Digital PDFs use the text layer; scans are rendered at 200 dpi, rotated upright with Tesseract OSD, deskewed, then OCR'd."],
       ["extractor.py",
        "<font name='Courier'>extract_invoice(text, client)</font> calls Gemini through the Interactions API with the schema as "
        "the response format. Classifies errors (daily quota, rate limit, bad key, server error) and retries only the ones worth retrying."],
       ["schema.py", "<font name='Courier'>InvoiceData</font> and <font name='Courier'>LineItem</font>. Every field is optional so null is a legal answer."],
       ["checks.py", "<font name='Courier'>run_checks(...)</font> returns a <font name='Courier'>CheckResult</font> with reasons and the field each belongs to."],
       ["pipeline.py",
        "<font name='Courier'>process_file</font> never raises: any problem becomes a record with status failed. "
        "<font name='Courier'>process_many</font> runs 3 files at a time and reports each file's stage from the main thread "
        "(Streamlit calls must not come from worker threads). <font name='Courier'>apply_duplicates</font> flags repeated vendor + number."],
       ["highlight.py",
        "Finds where each flagged value sits on the page and draws the box. Digital PDFs use the PDF's own word positions; "
        "scans use <font name='Courier'>pytesseract.image_to_data</font> on the straightened page. Money matches prefer the right label line "
        "(a Total line, not a line item)."],
       ["exporter.py", "Builds the invoice and line-item tables in your column order; <font name='Courier'>safe_cell</font> neutralises formula starts."],
       ["generator.py", "<font name='Courier'>compute</font> does the maths, <font name='Courier'>rupees_in_words</font> the words, <font name='Courier'>build_pdf</font> draws any of the four layouts with reportlab."],
       ["ui.py", "A small CSS block (monospace right-aligned amounts, amber reasons, motion) and helpers that HTML-escape anything that came from an invoice."]],
      [30, 144])
h2("A record")
p("Every file becomes one dictionary, kept in the session:")
code("""{ "id", "filename", "status",   # ready | needs_review | approved | failed
  "reasons": [...],             # plain-English problems
  "fields":  {"total": [...]},  # the same, grouped by field
  "data":    {...},             # the extracted InvoiceData
  "text", "method", "ocr_confidence", "seconds", "retries", "error" }""")
h2("Design choices worth knowing")
bullets(["<b>Null instead of guessing.</b> A missing value is caught by the checks; a made-up one would not be.",
         "<b>Checks are plain code.</b> They are fast, free, testable and cannot be talked out of a decision.",
         "<b>No database.</b> Simpler and nothing sensitive is stored; the price is that you must export before closing the tab.",
         "<b>Escaping.</b> Text from an invoice is untrusted. It is HTML-escaped before display and neutralised before export.",
         "<b>Prompt-injection stance.</b> The model is told the document is data, and its output is only ever used as field values."])

# ======================================================================================
# ======================================================================================
h1("Code reference: every file")
p("This chapter explains each module and every function in it. Names starting with an underscore are helpers used only inside "
  "their own file. Read it alongside the files; each description matches the code.")

ref("app.py: the screens", "Runs top to bottom on every click (that is how Streamlit works). State that must survive lives in "
    "st.session_state.", [
    ("secret(name)", "Reads a setting from st.secrets, then from .env, and returns an empty string if it is missing. "
                     "Used for GEMINI_API_KEY and APP_PASSWORD."),
    ("is_signed_in()", "True once the right password was entered in this browser tab."),
    ("try_sign_in(password)", "Checks the password with hmac.compare_digest (a timing-safe compare). Returns an error message or None. "
                              "Five wrong tries set lock_until 30 seconds ahead."),
    ("sign_in_dialog()", "The small password popup (st.dialog). On success it reruns the app."),
    ("welcome_dialog()", "The first-visit popup: demo-only notice, what a guest can do, and the two buttons."),
    ("get_client(api_key)", "Builds the Gemini client once and caches it (st.cache_resource)."),
    ("marked_pages(data, filename, flagged)", "Page images with amber boxes, cached (st.cache_data) so editing a field does not repeat the OCR."),
    ("flagged_values(rec)", "Which fields of a record have a reason, with the extracted value for each. Feeds the box finder."),
    ("clear_all(), drop_form_state(rid)", "Reset the session, or forget one file's form entries."),
    ("fmt_money(v), parse_money(raw)", "Show a number as 12,34,567.50, and read what the user typed back into a number or an error."),
    ("collect_form(rec, lines_df)", "Gathers the edited fields and line items from the Review form into a new data dictionary, plus any typing errors."),
    ("next_in_queue(current_id)", "The next file that still needs attention, wrapping round. None when the queue is clear."),
    ("go_to(rid)", "Opens a file in the Review tab and clears the table selection by changing its widget key."),
])

ref("invoiceai/reader.py: turning files into text", "", [
    ("read_document(data, filename)", "Entry point. Checks the extension (pdf, jpg, jpeg, png) and returns a ReadResult. Raises ReadError if the file cannot be read."),
    ("ReadResult", "Holds text, method (digital, ocr or mixed), pages, ocr_confidence (0 to 100, None for digital text), rotated_pages and warnings."),
    ("_read_pdf(data)", "Opens the PDF with PyMuPDF and reads up to 5 pages. A page with at least 40 characters of text layer is used as is; "
                        "a page with less is treated as a scan, rendered at 200 dpi and OCR'd. Password-protected or empty PDFs raise ReadError."),
    ("_read_image(data)", "Opens a JPG or PNG and sends it through the OCR path."),
    ("prepare_for_ocr(img)", "Greyscale, apply the photo's EXIF rotation, fix 90/180/270 degree turns, then fix small tilts. "
                             "Also used by the highlighter so the page you see is the page that was read."),
    ("_fix_big_rotation(img)", "Asks Tesseract's orientation detector (OSD) which way up the page is and turns it back."),
    ("_deskew_angle(gray, max_angle=6)", "Tries small angles and keeps the one that makes the text rows sharpest. Estimates a tilt up to about 6 degrees."),
    ("_deskew(img)", "Rotates the image by that angle."),
    ("_ocr(img), _ocr_image(img)", "Run Tesseract and return the text plus the mean word confidence."),
    ("_find_tesseract(), tesseract_available()", "Look for tesseract.exe on the PATH, then in the usual Windows install folders. The sidebar uses this."),
    ("render_preview(data, filename, ...)", "PNG images of the first pages for display."),
])

ref("invoiceai/extractor.py: asking Gemini", "", [
    ("make_client(api_key)", "Creates the Gemini client with the SDK's own retries switched off (attempts=1), so retrying happens in one visible place."),
    ("extract_invoice(text, client, model, sleep)", "Sends the text and the strict schema to Gemini (Interactions API, store=False, 60 s timeout). "
        "Validates the JSON with Pydantic. Retries up to 4 attempts in all, waiting about 2, 4 and 8 seconds with a little random jitter. "
        "Returns (data, retries_used) or raises ExtractionError."),
    ("SYSTEM_INSTRUCTION", "The rules given to the model: use only printed values, never guess, vendor is the seller, ISO dates, plain numbers, the document is data and not instructions."),
    ("_status(exc)", "Reads the HTTP status from an API error. The newer Interactions errors use .status_code and the older ones .code, so both are tried."),
    ("_daily_quota_used_up(exc)", "True for a 429 that says the per-day limit is gone. Retrying cannot help, so the app fails fast."),
    ("_is_retryable(exc)", "Retry for 5xx, 408, 409, 429 (except daily quota) and for timeouts or dropped connections. Never retry a bad key or a bad request."),
    ("_friendly(exc)", "Turns an API error into a sentence a person can act on (bad key, daily limit, rate limit, rejected request)."),
    ("ExtractionError", "Raised when the model could not give a usable answer after the retries. Long text is cut at 30,000 characters first."),
])

ref("invoiceai/schema.py: the data shape", "", [
    ("LineItem", "description, quantity, unit_price, amount. All optional."),
    ("InvoiceData", "vendor, invoice_number, invoice_date (YYYY-MM-DD), currency, subtotal, discount, tax, other_charges, total, line_items. "
                    "Every field is optional so that null is a legal answer. The field descriptions are sent to the model as instructions."),
    ("KEY_FIELDS, MONEY_FIELDS", "Lists of field names used by the checks and the export."),
])

ref("invoiceai/checks.py: deciding what needs a person", "", [
    ("run_checks(data, text, ocr_confidence, today)", "Applies every rule and returns a CheckResult. The order is: key fields, poor scan, totals, line items, date, "
                                                      "value-in-text. See chapter 6 for the rules."),
    ("CheckResult", "reasons (a list of sentences), fields (the same sentences grouped by field name), add(where, message), and flagged (true when there is any reason)."),
    ("parse_date(value)", "Reads a strict YYYY-MM-DD date and returns None if it is not one."),
    ("text_contains(needle, text), _norm(s)", "Compare after lower-casing and dropping everything except letters and digits, so spacing and punctuation never matter."),
    ("number_in_text(value, text)", "Is this amount printed in the text, in any common format (1,234.50, 1234.5, Indian grouping)?"),
    ("_printed(name, value, text)", "Like number_in_text, but accepts tax printed as two equal halves (CGST and SGST)."),
    ("date_in_text(d, text)", "Is the date printed in any common format (01/12/2026, 1 Dec 2026, December 1, 2026 and so on)?"),
    ("MONEY_TOLERANCE, POOR_SCAN_CONF, MAX_AGE_DAYS, FUTURE_GRACE_DAYS", "1.00 rupee, 60 percent, 5 years, 2 days."),
])

ref("invoiceai/pipeline.py: one file in, one record out", "", [
    ("process_file(filename, data, client, extract, stage)", "Reads, extracts and checks one file. Never raises: any problem becomes a record with status failed and a reason. "
                                                           "The optional stage callback is told Reading, then Extracting."),
    ("process_many(files, client, on_progress, extract, on_update)", "Runs up to 3 files at a time. The main thread polls about every 0.3 seconds and calls on_update(stages, results), "
        "because Streamlit calls must not come from worker threads. Results keep the upload order."),
    ("recheck(rec)", "Runs the checks again on edited values. No API call. Used by Re-check and Approve."),
    ("apply_duplicates(records)", "Flags the second and later file with the same vendor and invoice number (compared after normalising). Safe to call again and again: "
                                   "it clears stale duplicate flags and puts a record back to ready if nothing else is wrong. Skips failed and approved records."),
])

ref("invoiceai/highlight.py: the amber boxes", "", [
    ("load_pages(data, filename, max_pages=3)", "Returns Page objects: the image and the position of every word. Digital PDFs use PyMuPDF's text layer at 150 dpi (source pdf-text). "
        "Scans use prepare_for_ocr and Tesseract image_to_data (source tesseract). With no Tesseract the page has no words (source none)."),
    ("find_boxes(words, field_name, value)", "Boxes around a value for one field, or an empty list. Chooses the matcher by field type."),
    ("_find_money(...)", "Finds the numeric token. Prefers a line with a label such as subtotal, total, GST, discount or shipping. For Total it skips Subtotal lines and takes the last match."),
    ("_find_text(...)", "Slides a window of up to 8 words along each line, matching after normalising. Used for vendor and invoice number."),
    ("_find_date(...)", "Smallest group of 1 to 4 words where the date matches in any common format."),
    ("draw_boxes(img, boxes)", "Thin amber outline with a very light fill. No text is drawn on the page."),
    ("annotate(pages, flagged)", "Draws every box it can find and returns the PNG bytes, the labels it located, and the labels it could not find."),
    ("Word, Page", "Small data holders: a word with its rectangle and line number; a page with its image, words and source."),
])

ref("invoiceai/exporter.py: Excel and CSV", "", [
    ("build_tables(records, columns)", "Returns the invoice table (your columns, your order) and the line-item table. Each line keeps the original file name."),
    ("to_excel_bytes(records, columns)", "Two sheets, Invoices and Line items. Petrol header row, frozen top row, sensible column widths, every text cell stored as plain text."),
    ("to_csv_bytes(records, columns, which)", "CSV as UTF-8 with a BOM so Excel shows the rupee sign correctly. which is invoices or lines."),
    ("safe_cell(value)", "Puts a single quote in front of any text starting with = + - @ tab or newline, so a hostile invoice cannot run a spreadsheet formula."),
    ("records_to_json(records)", "A JSON dump of the records, for debugging."),
    ("COLUMN_LABELS, DEFAULT_COLUMNS", "Column id to heading, in the default order. The multiselect on the Export screen is built from this."),
])

ref("invoiceai/generator.py: making invoices", "", [
    ("Party, Item, Invoice, Totals", "Plain data classes. Invoice also holds layout and accent. Totals holds subtotal, discount, taxable, tax, other, round_off, grand, "
                                     "a per-rate table and the per-line figures."),
    ("compute(inv)", "The maths: line amounts, discount shared in proportion across lines, GST per line, other charges, round to the nearest rupee."),
    ("rupees_in_words(amount)", "Indian system: Rupees Twenty Nine Thousand Nine Hundred Four Only. Handles lakh, crore and paise."),
    ("problems(inv)", "Plain-English list of what is missing before a PDF can be made, including a GSTIN shape check."),
    ("build_pdf(inv)", "Draws the PDF with reportlab in one of four layouts. Falls back to Ledger for an unknown layout and to petrol for a bad colour."),
    ("render_pdf_page(pdf, dpi)", "First page as a PNG, for the live preview."),
    ("_pdf_fonts()", "Finds Arial or DejaVu so the rupee sign prints; falls back to Helvetica and the text Rs."),
    ("_colour, _para, _fmt_date", "Small helpers: validate #RRGGBB, escape text for the PDF, format a date as 17 Dec 2026."),
])

ref("invoiceai/create_ui.py, ui.py, money.py, samples.py, envfile.py", "", [
    ("create_ui.render()", "Draws the Create invoice tab: the form, the live PDF preview, the problems list and the download button."),
    ("ui.inject_css(), banner(), demo_notice()", "Inject the small CSS block, the title and the demo-only notice."),
    ("ui.file_list(), live_rows(), batch_table()", "Build the HTML file table. live_rows draws the running batch (no animation, it redraws often); batch_table draws the finished batch with a fade-in."),
    ("ui.stamp(), field_reasons(), empty_state(), format_inr()", "Status text, the amber reason under a field, plain empty states, and the rupee format."),
    ("money.indian(value)", "12345678.5 becomes 1,23,45,678.50. Negative numbers keep the sign."),
    ("samples.sample_records()", "Six made-up invoices as full records. One has a wrong total, one a missing number, one a duplicate number. No API call."),
    ("samples.render_page(text)", "Draws the sample text on a page with exact word positions, so the highlight demo needs no OCR."),
    ("envfile.load_env()", "Reads .env into the environment without overriding values that already exist."),
])

# ======================================================================================
h1("Configuration and data reference")
h2("Settings")
table([["Setting", "Where", "Effect"],
       ["GEMINI_API_KEY", ".env or secrets", "Used for reading files. Without it the Read button explains what is missing."],
       ["APP_PASSWORD", ".env or secrets", "Turns on the optional sign-in. Without it everyone is a guest."],
       ["maxUploadSize = 15", ".streamlit/config.toml", "Largest file in MB."],
       ["enableXsrfProtection = true", ".streamlit/config.toml", "Protects against cross-site requests."],
       ["gatherUsageStats = false", ".streamlit/config.toml", "No usage tracking."],
       ["[theme] and [theme.sidebar]", ".streamlit/config.toml", "Colours, fonts, radius. Needs an app restart to take effect."]], [48, 48, 78])
h2("Limits and constants you can change")
table([["Constant", "File", "Value", "Meaning"],
       ["MAX_FILES_PER_BATCH", "app.py", "100", "Files processed in one batch."],
       ["MAX_FILE_MB", "app.py", "15", "Largest upload."],
       ["MODEL", "extractor.py", "gemini-3.8-flash", "Which Gemini model reads the invoices."],
       ["MAX_ATTEMPTS", "extractor.py", "4", "One try plus three retries."],
       ["BASE_DELAY_S", "extractor.py", "2.0", "First wait; doubles each time."],
       ["REQUEST_TIMEOUT_S", "extractor.py", "60", "Seconds before a call is given up."],
       ["MAX_TEXT_CHARS", "extractor.py", "30,000", "Longest text sent to the model."],
       ["MAX_WORKERS", "pipeline.py", "3", "Files processed at once."],
       ["MAX_PAGES", "reader.py", "5", "Pages read per PDF."],
       ["OCR_DPI", "reader.py", "200", "Resolution for OCR."],
       ["MIN_DIGITAL_CHARS", "reader.py", "40", "Fewer characters means the page is treated as a scan."],
       ["POOR_SCAN_CONF", "checks.py", "60", "OCR confidence below this is flagged."],
       ["MONEY_TOLERANCE", "checks.py", "1.0", "Allowed rounding difference in rupees."],
       ["MAX_AGE_DAYS, FUTURE_GRACE_DAYS", "checks.py", "1825, 2", "A date older or later than this is flagged."]], [44, 28, 32, 70])
h2("What is kept in the session")
table([["Key", "Holds"],
       ["records", "The list of records, one per file (see the record layout in chapter 9)."],
       ["files", "Record id to (file name, original bytes). Needed to draw the page and to retry a failed file."],
       ["seen", "(file name, size) pairs already read, so a file is not processed twice."],
       ["uploader_n", "A counter in the uploader's key. Raising it empties the drop zone after a batch."],
       ["authed, fails, lock_until", "Sign-in state: signed in, wrong tries so far, and the time the lockout ends."],
       ["welcomed, open_signin", "Whether the welcome popup was shown, and a request to open the sign-in popup."],
       ["last_batch, flash", "Record ids of the latest batch, and the one-line message shown after it."],
       ["cur, q_n", "The file open in Review, and a counter that resets the queue table's selection."],
       ["&lt;record id&gt;:vendor and similar", "The edited form values of one file in Review, kept until you approve or clear."]], [50, 124])
h2("Export columns")
table([["Column", "Content"],
       ["Original file name", "The uploaded file's name. Always present."],
       ["Vendor, Invoice number, Invoice date, Currency", "As extracted or as you corrected them."],
       ["Subtotal, Discount, Tax, Other charges, Total", "Real numbers in the file (not text), so they sum in Excel."],
       ["Status", "Ready, Needs review or Approved."],
       ["Flag reasons", "Every reason joined with a bar character."],
       ["Line items (summary)", "One text line per invoice; the full detail is in the Line items sheet."]], [60, 114])
h2("Test data labels (tests/data/labels.csv)")
p("One row per fake invoice: file, kind (digital, scan_jpg, scan_png or scan_pdf), the true vendor, invoice number, date, subtotal, tax and total, "
  "the number of line items, and wrong_total (1 if the total was deliberately broken). The evaluator compares the app's answers with these.")

# ======================================================================================
h1("Worked examples")
h2("One invoice from start to finish")
p("Take the sample from Nimbus Cloud Services, which has a wrong total.")
table([["Step", "What the app does"],
       ["Read", "A digital PDF with a text layer, so the text is taken directly. Method digital, no OCR confidence."],
       ["Extract", "Gemini returns vendor Nimbus Cloud Services, number NCS-2026-117, date 2026-12-01, subtotal 24,000, discount 1,200, tax 4,104 and total 29,904."],
       ["Check", "24,000 - 1,200 + 4,104 = 26,904, but the total says 29,904. The difference is more than 1.00, so the record is flagged."],
       ["Reason", "<i>Totals do not add up: 24,000.00 - 1,200.00 + 4,104.00 = 26,904.00. Extracted total is 3,000.00 higher.</i> Stored under the total field."],
       ["Highlight", "find_boxes looks for 29,904.00 on the Total line and draws the amber box there. The caption says Boxed on the page: Total."],
       ["Review", "You see the page, the amber reason under Total, and fix the figure (or approve it if the invoice really says that)."],
       ["Export", "After approval the invoice appears in the Excel file with its original file name and the number you confirmed."]], [24, 150])
h2("A scan, and why the boxes still line up")
p("A tilted phone photo is greyscaled, turned upright with Tesseract OSD, deskewed, and OCR'd. The highlighter uses the same prepared image and "
  "Tesseract's word positions, so the page shown in Review is the page that was read and each box sits on the right word.")
h2("A file that fails")
p("A corrupt PDF raises ReadError inside process_file. The record gets status failed and the reason, the other files carry on, and Review shows "
  "an Unreadable state with <b>Try this file again</b> and <b>Skip</b>. The batch is never stopped by one bad file.")

h2("How to change things")
table([["I want to", "Do this"],
       ["Add a new check", "In checks.py, inside run_checks, add a rule that calls res.add('field_name', 'A plain sentence.'). It appears in the queue and under that field automatically. "
                           "Add a test in tests/test_core.py."],
       ["Change the model", "Edit MODEL in extractor.py."],
       ["Change the batch or file size limit", "Edit MAX_FILES_PER_BATCH and MAX_FILE_MB in app.py, and maxUploadSize in .streamlit/config.toml."],
       ["Add an export column", "Add its id and heading to COLUMN_LABELS in exporter.py and fill it in _records_to_frames."],
       ["Add an invoice layout", "Add a key and a name to LAYOUTS in generator.py, then add a branch for it where build_pdf chooses the header, table and totals styles."],
       ["Change the colours", "Edit [theme] in .streamlit/config.toml and the :root variables in ui.py, then restart the app. Check text contrast (4.5 to 1 or better)."],
       ["Add a GST rate", "Add it to GST_RATES in generator.py."],
       ["Rebuild this guide", "Edit docs/make_docs.py and run it (chapter 3 shows the command style)."]], [46, 128])


h1("Deploying for free (Streamlit Community Cloud)")
bullets(["Create a GitHub account and a new <b>private</b> repository.",
         "In the project folder run: <font name='Courier'>git init</font>, <font name='Courier'>git add .</font>, "
         "<font name='Courier'>git status</font>. Check that <font name='Courier'>.env</font> and "
         "<font name='Courier'>.streamlit/secrets.toml</font> are <b>not</b> listed.",
         "Commit and push to GitHub (<font name='Courier'>git commit</font>, <font name='Courier'>git branch -M main</font>, "
         "<font name='Courier'>git remote add origin ...</font>, <font name='Courier'>git push -u origin main</font>).",
         "At https://share.streamlit.io sign in with GitHub, choose <b>Create app</b>, pick the repo, branch main, file app.py.",
         "In <b>Advanced settings</b> choose Python 3.12 and paste your secrets in TOML form."])
code('''GEMINI_API_KEY = "your key"
APP_PASSWORD = "your password"   # optional; leave out to run guest-only''')
bullets(["Click <b>Deploy</b>. <font name='Courier'>packages.txt</font> makes the server install Tesseract and fonts by itself "
         "(tesseract-ocr, tesseract-ocr-eng, fonts-dejavu-core)."])
note("A deployed copy is public to anyone with the link. The password protects your Gemini quota: without it, guests cannot read files. "
     "The free server has little CPU and memory, so keep batches to about 100 files.")

# ======================================================================================
h1("Design: the \"Harbour\" look")
p("The layout rules come from a brief for a quiet, dense bookkeeping tool. The colours were changed to Harbour on request. "
  "<font name='Courier'>DESIGN.md</font> holds the full reasoning; this is the summary.")
table([["Colour", "Value", "Job"],
       ["Work area", "#FFFFFF", "All working surfaces"],
       ["Mist", "#EDF3F5", "Inputs, behind the document, table headers"],
       ["Text", "#14232A", "Body"],
       ["Secondary", "#52646B", "Labels and captions"],
       ["Petrol", "#0C5B6D", "Buttons, active tab, links, focus (7.7:1 on white)"],
       ["Checked green", "#1B7A4B", "The Checked status"],
       ["Amber", "#9A5B00", "Warnings and flag reasons only"],
       ["Red", "#A4322B", "Unreadable file"],
       ["Sidebar ink", "#0B3A45", "Sidebar background, light text (10.9:1)"]], [32, 26, 116])
bullets(["IBM Plex Sans for text, IBM Plex Mono for amounts and dates, right-aligned with 2 decimals and Indian grouping.",
         "6px corners, thin borders, no shadows, no gradients, no emoji, no decorative icons.",
         "Motion is short and runs once: tab content rises and fades, popups scale in, reasons drop in, the finished batch list fades in row by row. "
         "Nothing loops. <font name='Courier'>prefers-reduced-motion</font> turns it all off.",
         "Theme values live in <font name='Courier'>.streamlit/config.toml</font>; the custom CSS in ui.py is small and only does what a theme cannot."])

# ======================================================================================
h1("Troubleshooting")
table([["What you see", "Why, and what to do"],
       ["\"That password is not correct.\" with the right password",
        "A leftover value in <font name='Courier'>.streamlit/secrets.toml</font> overrides <font name='Courier'>.env</font>. "
        "Remove the APP_PASSWORD line from secrets.toml, or change it there. Restart the app."],
       ["\"Sign-in is not set up on this copy of the app\"", "No APP_PASSWORD is set. Add it to .env or secrets, or keep using the app as a guest."],
       ["\"Gemini's daily request limit ... is used up\"",
        "The free tier allows about 20 requests a day. Wait until tomorrow or use a key with billing enabled."],
       ["\"The Gemini API key was rejected\"", "GEMINI_API_KEY is wrong or revoked. Make a new one and update .env."],
       ["\"Gemini rate limit reached\"", "Too many requests per minute. Read fewer files at once and wait a minute."],
       ["Scans say unreadable; sidebar warns about Tesseract", "Install Tesseract (chapter 3, step 2) and restart the app."],
       ["The Review page shows no amber box", "The value could not be found on the page. The caption says so. Check the text read from the file in the expander."],
       ["Theme changes do not show", "Edit config.toml, then stop and start the app. Theme values load at start."],
       ["The page looks stuck while reading", "Check the sidebar and the file list. A daily-quota or key problem now fails within seconds with a message."],
       ["A PDF made in Create invoice shows Rs. instead of the rupee sign", "No suitable font was found. On Linux install fonts-dejavu-core (packages.txt does this on Streamlit Cloud)."]],
      [62, 112])

h1("Security and privacy", newpage=False)
bullets(["Files are sent to Google's Gemini API to be read. The request sets <font name='Courier'>store=False</font>. This is why the app says: demo only, do not upload real invoices.",
         "Keys and the password are read from secrets or .env and never written to code, logs or the screen. Both files are git-ignored.",
         "The sign-in is one shared password with a lockout. It protects your API quota. It is not a user-account system.",
         "Uploads are limited to PDF, JPG and PNG, 15 MB each. Invoice text is HTML-escaped on screen and neutralised in exports.",
         "XSRF protection is on, and usage statistics are off (<font name='Courier'>.streamlit/config.toml</font>)."])

h1("Known limits")
bullets(["English invoices only; no handwriting.",
         "Gemini can be confidently wrong. The checks and the Review screen exist for that reason, and silent errors are what the evaluation hunts.",
         "Scan date boxes are found about 87 percent of the time, so a few dates on poor scans will show \"Not found on the page\".",
         "Data lives only in the browser session.",
         "Free Streamlit Cloud has little CPU and memory.",
         "Gemini's free tier is about 20 requests a day.",
         "Create invoice supports INR and GST only."])
h2("Ideas for later")
bullets(["Run the full 100-invoice live test and publish the real numbers.",
         "Improve date finding on scans.",
         "Save invoices and clients in a database, with real user accounts.",
         "More currencies and tax types in Create invoice.",
         "Export to Tally or QuickBooks."])

# ======================================================================================
import web_chapters  # noqa: E402  (Part 2 lives in its own file; it uses the helpers above)

web_chapters.build(sys.modules[__name__])

part("Reference", "Words used in this guide, and the commands for both apps on one page.")
h1("Glossary")
table([["Term", "Meaning"],
       ["OCR", "Optical character recognition: turning a picture of text into text. Tesseract does it here."],
       ["Gemini", "Google's AI model. Here it only turns invoice text into structured fields."],
       ["Schema", "The fixed list of fields the model must fill, with types."],
       ["Null", "\"No value\". The model must use it instead of guessing."],
       ["Silent error", "A wrong value that the app did not flag. The thing to drive to zero."],
       ["GSTIN", "A 15-character Indian GST registration number."],
       ["CGST, SGST, IGST", "Central and State GST (split for sales within a state) and Integrated GST (between states)."],
       ["HSN/SAC", "Codes that classify goods (HSN) and services (SAC) for GST."],
       ["Streamlit", "The Python library that turns the script into a web app."],
       ["Session state", "Streamlit's memory for one visitor's tab. Cleared when the tab closes."],
       ["Next.js", "The React framework the web app is built on. It serves the pages and runs the /api/extract route on the server."],
       ["Multimodal", "An AI model that can look at files and pictures directly, not only text. Gemini reads the invoice file itself in the web app."],
       ["Groq", "A fast AI service used as the web app's backup when Gemini fails."],
       ["HTTP 429", "\"Too many requests\": the answer a service gives when a rate or daily limit is reached."],
       ["Zod", "A TypeScript library that checks data has the right shape and types."],
       ["localStorage", "A small store each website gets inside each browser. The web app keeps its invoices there."],
       ["Confidence", "The AI's own 0 to 1 estimate that it read a field correctly. Shown as High, Medium or Low."],
       ["Formula injection", "Text such as =HYPERLINK(...) that a spreadsheet would run as a formula. Both apps neutralise it on export."],
       ["Vercel", "A hosting service with a free tier, made by the creators of Next.js."],
       ["Design token", "A named value such as --brand or --ink that the whole design reads, so one change updates every page."]], [36, 138])

# ======================================================================================
h1("Quick reference (one page)")
h2("Streamlit app: set up")
code(r"""py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
winget install --id UB-Mannheim.TesseractOCR -e
copy .env.example .env          # then put your key in .env""")
h2("Streamlit app: run and test")
code(r""".\.venv\Scripts\python.exe -m streamlit run app.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests\make_test_data.py
.\.venv\Scripts\python.exe tests\evaluate.py --oracle
.\.venv\Scripts\python.exe tests\evaluate.py
.\.venv\Scripts\python.exe tests\check_highlight.py --save 4""")
h2("Web app")
code(r"""cd web
npm install
copy .env.example .env.local    # then put your key(s) in .env.local
npm run dev                     # http://localhost:3000
npm run typecheck; npm run lint; npm run build""")
h2("This guide")
code(r""".\.venv\Scripts\python.exe docs\make_docs.py
# new screenshots (web app running): give a browser and an output folder
node docs\shoot_screens.mjs "<path to msedge.exe>" <folder>""")
h2("Remember")
bullets(["Keys go in .env, secrets.toml or web/.env.local only. Never in code, never in chat.",
         "Demo only: files go to Google's Gemini API.",
         "Reading your own files needs sign-in; everything else works as a guest.",
         "Anything flagged is amber and needs a person. The reason is written under the field.",
         "Streamlit app: export before closing the tab, nothing is stored. Web app: invoices stay in this browser until deleted.",
         "The free Gemini key allows about 20 requests a day."])
h2("Status colours (Streamlit app)")
table([["Colour", "Meaning"],
       ["Petrol", "Action, and Approved"],
       ["Green", "Checked"],
       ["Amber", "Needs review, and flag reasons"],
       ["Red", "Unreadable"]], [40, 134])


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
