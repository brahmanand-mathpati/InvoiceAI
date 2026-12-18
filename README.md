<div align="center">

# InvoiceAI

**Invoices in. Checked data out.**

Read invoices and receipts with AI, check every number with plain code,
and only look at the ones that don't add up.

![Python](https://img.shields.io/badge/Python-3.12-1c1b17?style=flat-square&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-app-1c1b17?style=flat-square&logo=streamlit&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-1c1b17?style=flat-square&logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-1c1b17?style=flat-square&logo=typescript&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-+%20Groq%20backup-1c1b17?style=flat-square&logo=googlegemini&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-e4f222?style=flat-square)](LICENSE)

<img src="docs/img/01-landing.jpg" alt="InvoiceAI web app landing page" width="860">

</div>

---

## The problem

Small finance teams still type invoices into spreadsheets by hand: about five minutes each, and
mistakes slip through. An AI model can read an invoice in seconds, but it can also be **confidently
wrong**. InvoiceAI uses the AI for reading and never for judging. Plain code recomputes the sums, checks
the dates and looks for duplicates, and every problem is explained in one plain sentence next to the
original file.

## Two apps, one idea

| | **Streamlit app** (project root) | **Web app** ([`web/`](web/)) |
|---|---|---|
| **Built with** | Python, Streamlit, PyMuPDF, Tesseract OCR | Next.js 16, React 19, Tailwind 4, shadcn/ui, Recharts |
| **AI** | Gemini reads the text taken from the file | Gemini reads the file itself; **Groq** takes over on a 429 or error |
| **Made for** | Indian invoices (rupees, GST, lakh and crore) | Any currency, spend categories |
| **Review** | The invoice page with amber boxes on wrong values | File preview next to a form with a confidence badge per field |
| **Output** | Excel and CSV | CSV, JSON and a spending dashboard |
| **Extras** | GST invoice maker with 4 PDF layouts | Time-saved counter, dark mode, mock QuickBooks button |
| **Runs at** | `localhost:8501` | `localhost:3000` |

## What it catches

| Check | Example message |
|---|---|
| Totals don't add up | `Subtotal + tax = USD 850.30, but the total says USD 880.30 (USD 30.00 more).` |
| Line items don't match the subtotal | `Line items add up to USD 760.00, but the subtotal says USD 773.00.` |
| Duplicate invoice | `Possible duplicate: Brightline Marketing BLM-2041 is already saved.` |
| Missing key fields | `Missing vendor, total.` |
| Impossible dates | `Invoice date "20/11/26" is not a real date in YYYY-MM-DD form.` |
| Value not on the page *(Streamlit)* | The extracted number can't be found in the document text. |
| Poor scan *(Streamlit)* | OCR confidence is under 60 percent. |

The AI is told to copy only what is printed and to leave a field **empty rather than guess**. An empty
field is caught by the checks; an invented one would not be.

## Screenshots

<table>
<tr>
<td width="50%"><img src="docs/img/03-review-form.jpg" alt="Review form with a flagged total"><br><sub><b>Review.</b> The wrong total is flagged and explained. Fix it and the warning clears.</sub></td>
<td width="50%"><img src="docs/img/05-dashboard.jpg" alt="Dashboard"><br><sub><b>Dashboard.</b> Spend by month, category and vendor, and what is waiting for you.</sub></td>
</tr>
<tr>
<td><img src="docs/img/04-invoices.jpg" alt="Invoices table"><br><sub><b>Invoices.</b> Search, filter by status, sort, export CSV or JSON.</sub></td>
<td><img src="docs/img/07-dashboard-dark.jpg" alt="Dashboard in dark mode"><br><sub><b>Dark mode</b>, with its own colours.</sub></td>
</tr>
</table>

## Quick start

### Web app

Needs Node.js 20 or newer.

```powershell
cd web
npm install
copy .env.example .env.local     # add GEMINI_API_KEY and, optionally, GROQ_API_KEY
npm run dev                      # http://localhost:3000
```

No key yet? Click **Try a sample**. The 4 bundled samples work without any key.

### Streamlit app

Needs Python 3.12, plus [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) for scans and photos.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
winget install --id UB-Mannheim.TesseractOCR -e
copy .env.example .env           # add GEMINI_API_KEY (APP_PASSWORD is optional)
.\.venv\Scripts\python.exe -m streamlit run app.py
```

No key yet? Open the sidebar and choose **Load sample invoices**.

### Free API keys

| Key | Where | Used by |
|---|---|---|
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | both apps |
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) | web app (backup) |

Keys are read on the server only and live in git-ignored files (`.env`, `.streamlit/secrets.toml`,
`web/.env.local`). Never commit them.

## How it works

```
 upload ──> read ──> extract ──> check ──> review ──> export
            PDF text   Gemini      plain     a person    CSV / JSON /
            or OCR     (Groq as    code      fixes and   Excel
                        backup)              approves
```

1. **Read.** The Streamlit app reads digital PDFs directly and uses OCR for scans, turning tilted pages upright first. The web app sends the file straight to Gemini, which can read PDFs and pictures.
2. **Extract.** The model fills a strict schema: vendor, number, dates, currency, line items, subtotal, tax and total (the web app also adds terms and a spend category per line). Answers are validated with Pydantic (Python) or Zod (web app).
3. **Check.** Plain code decides the status. Nothing the model says is taken on trust.
4. **Review.** Flagged invoices form a queue. The reason is written next to the field it concerns.
5. **Export.** Spreadsheet exports are protected against formula injection (`=HYPERLINK(...)` in an invoice cannot run).

## Project structure

```
app.py, invoiceai/      Streamlit app: reader, extractor, checks, highlight, exporter, invoice maker
tests/                  58 tests, a 100-invoice test-data generator, accuracy and highlight scripts
web/                    Next.js app
  src/app/              pages (landing, upload, review, invoices, dashboard) and /api/extract
  src/lib/              AI call with fallback, checks, storage, samples, export
  public/samples/       4 sample invoices: clean, photo, wrong total, duplicate
docs/                   54-page PDF guide and the script that builds it
```

## Testing and honest status

```powershell
.\.venv\Scripts\python.exe -m pytest -q          # Streamlit app: 58 tests, no API key needed
cd web; npm run typecheck; npm run lint; npm run build
```

| What | Result |
|---|---|
| Streamlit unit and app tests | 58 pass |
| Page boxes on 70 digital test PDFs | 100% on vendor, number, date, subtotal, tax, total |
| Page boxes on 30 rotated or blurred scans | 97% on most fields, 87% on the date |
| Planted wrong totals caught (10) | 10 of 10 |
| Web app type check, lint, build | Pass |
| **Live AI accuracy** | **Not measured yet.** The free Gemini tier ran out of daily requests. No accuracy numbers are claimed until a real run is done. |

## Deploy for free

- **Streamlit app:** [Streamlit Community Cloud](https://share.streamlit.io). Point it at `app.py`, choose Python 3.12, paste your secrets. `packages.txt` installs Tesseract.
- **Web app:** [Vercel](https://vercel.com/new). Set **Root Directory** to `web` and add `GEMINI_API_KEY` (and `GROQ_API_KEY`) as environment variables.

## Documentation

The full guide is **[docs/InvoiceAI_Documentation.pdf](docs/InvoiceAI_Documentation.pdf)**. It covers setup, every
screen, the samples, how extraction and the checks work, the design decisions, a code reference for
every file, troubleshooting and a 2-minute demo script.

## Limits

- **Demo only.** Files are sent to Google Gemini (and Groq in the web app). Do not upload real invoices.
- English invoices only, no handwriting.
- No user accounts or database. The Streamlit app keeps data for the session; the web app keeps it in your browser.
- Gemini's free tier allows only a small number of requests a day.
- The QuickBooks button in the web app is a labelled mock.

## Contributing

Bug reports, ideas and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first,
and follow the [Code of Conduct](CODE_OF_CONDUCT.md). Found a security problem? See [SECURITY.md](SECURITY.md)
and report it privately.

## Author

Built and maintained by **brahmanandmathpati**.

## License

Released under the [MIT License](LICENSE). You are free to use, change and share it; keep the copyright notice.
