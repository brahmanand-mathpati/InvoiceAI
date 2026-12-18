<div align="center">

# InvoiceAI

**Invoices in. Checked data out.**

Read invoices and receipts with AI, check every number with plain code,
and only look at the ones that don't add up.

![Next.js](https://img.shields.io/badge/Next.js-16-1c1b17?style=flat-square&logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-1c1b17?style=flat-square&logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind-4-1c1b17?style=flat-square&logo=tailwindcss&logoColor=white)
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

## Features

- **Upload anything.** PDF, JPG or PNG, up to 4 MB each, several at once. Gemini reads the file itself, so photos and scans work too.
- **Never stuck on a limit.** If Gemini fails or hits its free limit (HTTP 429), **Groq** takes over automatically.
- **Checked, not trusted.** Plain code recomputes the sums, validates dates and finds duplicates.
- **Review side by side.** The original file next to an editable form, with a High / Medium / Low confidence badge on every field. Fix a value and the warning clears at once.
- **Invoices table.** Search, filter by status, sort, and export to CSV or JSON, safe from spreadsheet formula tricks.
- **Dashboard.** Total spend, spend by month, category and vendor, what is waiting for review, and the time saved.
- **Works with no key.** Click **Try a sample**: 4 bundled invoices (clean, photo, wrong total, duplicate) run without any API key.
- **Light and dark mode, phone layout**, and a design based on a real finance website.

## Built with

| Part | Tools |
|---|---|
| App | Next.js 16 (App Router), React 19, TypeScript |
| UI | Tailwind CSS 4, shadcn/ui, Recharts, lucide icons, Hanken Grotesk + IBM Plex Mono |
| AI | Google Gemini (`@google/genai`), Groq as backup, Zod to validate every answer |
| Data | The browser's localStorage. No database and no accounts |
| Hosting | Vercel |

## What it catches

| Check | Example message |
|---|---|
| Totals don't add up | `Subtotal + tax = USD 850.30, but the total says USD 880.30 (USD 30.00 more).` |
| Line items don't match the subtotal | `Line items add up to USD 760.00, but the subtotal says USD 773.00.` |
| Duplicate invoice | `Possible duplicate: Brightline Marketing BLM-2041 is already saved.` |
| Missing key fields | `Missing vendor, total.` |
| Impossible dates | `Invoice date "20/11/26" is not a real date in YYYY-MM-DD form.` |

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

Needs Node.js 20 or newer.

```powershell
git clone https://github.com/brahmanand-mathpati/InvoiceAI.git
cd InvoiceAI/web
npm install
copy .env.example .env.local     # add GEMINI_API_KEY and, optionally, GROQ_API_KEY
npm run dev                      # http://localhost:3000
```

No key yet? Click **Try a sample**. The 4 bundled samples work without any key.

### Free API keys

| Key | Where | Needed? |
|---|---|---|
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | main AI |
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) | optional backup |

Keys are read on the server only (`web/src/lib/extract.ts`) and live in `web/.env.local`, which is
git-ignored. Never commit them.

## How it works

```
 upload ──> extract ──> check ──> review ──> export
            Gemini       plain     a person    CSV / JSON
            (Groq as     code      fixes and
             backup)               approves
```

1. **Read and extract.** The file goes to Gemini, which reads PDFs and pictures directly. The model fills a strict schema: vendor, number, dates, currency, terms, line items with a spend category, subtotal, tax and total. Every answer is validated with Zod.
2. **Fall back.** If Gemini returns an error or its free limit (429), Groq reads the file instead.
3. **Check.** Plain code decides the status. Nothing the model says is taken on trust.
4. **Review.** Flagged invoices form a queue. The reason is written next to the field it concerns.
5. **Export.** Spreadsheet exports are protected against formula injection (`=HYPERLINK(...)` in an invoice cannot run).

## Project structure

```
web/                    the Next.js app
  src/app/              pages (landing, upload, review, invoices, dashboard) and /api/extract
  src/lib/              AI call with fallback, checks, storage, samples, export
  src/components/       header, badges, charts and other parts
  public/samples/       4 sample invoices: clean, photo, wrong total, duplicate
docs/                   PDF guide, its screenshots and the scripts that build it
```

## Testing and honest status

```powershell
cd web
npm run typecheck
npm run lint
npm run build
```

| What | Result |
|---|---|
| Type check, lint, production build | Pass |
| No-key mode: all 4 samples, the wrong-total and duplicate flags | Pass |
| Bad files (wrong type, over 4 MB) get a plain message | Pass |
| **Live AI accuracy** | **Not measured yet.** The free Gemini tier ran out of daily requests. No accuracy numbers are claimed until a real run is done. |

## Deploy for free on Vercel

1. Import this repository at [vercel.com/new](https://vercel.com/new).
2. Set **Root Directory** to `web`.
3. Add `GEMINI_API_KEY` (and `GROQ_API_KEY`) under Environment Variables.
4. Deploy. Each visitor's invoices stay in their own browser.

## Documentation

The full guide is **[docs/InvoiceAI_Documentation.pdf](docs/InvoiceAI_Documentation.pdf)**. It covers setup, every
screen, the samples, how extraction and the checks work, the design decisions, a code reference for
every file, troubleshooting and a 2-minute demo script ([web/DEMO_SCRIPT.md](web/DEMO_SCRIPT.md)).

## Limits

- **Demo only.** Files are sent to Google Gemini (and to Groq as a backup). Do not upload real invoices.
- English invoices only, no handwriting.
- No user accounts or database. Invoices stay in your browser until you delete them.
- Groq cannot read scanned PDFs, so the backup helps for digital PDFs and pictures only.
- Gemini's free tier allows only a small number of requests a day.
- The QuickBooks button is a labelled mock.

## Contributing

Bug reports, ideas and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first,
and follow the [Code of Conduct](CODE_OF_CONDUCT.md). Found a security problem? See [SECURITY.md](SECURITY.md)
and report it privately.

## Author

Built and maintained by **brahmanandmathpati**.

## License

Released under the [MIT License](LICENSE). You are free to use, change and share it; keep the copyright notice.
