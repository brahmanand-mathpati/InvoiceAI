# InvoiceAI (Next.js)

A demo web app that reads invoices with an LLM, checks the maths in plain code, and sends anything
suspicious to a person for review. **Demo only: do not upload real invoices.**

- **Upload** PDFs, JPGs and PNGs (drag and drop, several at once), or try 4 bundled samples.
- **Gemini** reads the file directly (multimodal). On a 429 or any other error, **Groq** takes over.
- Answers are validated with **Zod**; an invalid answer gets one retry with the error explained.
- **Checks:** line items = subtotal, subtotal + tax = total, missing key fields, bad dates, duplicates
  (same vendor + invoice number). Any failure sets the status to **Needs review** and shows why.
- **Review** the invoice next to an editable form with a confidence badge on every field.
- **Invoices** table with search, status filter and CSV / JSON export (formula-injection safe).
- **Dashboard** with total spend, count, average processing time, needs-review count, spend by
  category and top vendors. 15 made-up invoices are seeded on first visit; one click removes them.
- Light and dark theme, works on phones. Data is kept in the browser's `localStorage`; there is no
  database and no login.

## Run it

Needs Node 20 or newer.

```powershell
cd web
npm install
copy .env.example .env.local     # then paste your key(s) into .env.local
npm run dev
```

Open http://localhost:3000.

With no key at all the app still runs: the 4 bundled samples use stored answers (labelled
"Precomputed sample") and real uploads explain that a key is missing.

Other commands: `npm run build`, `npm run start`, `npm run lint`, `npm run typecheck`.

> The npm scripts call Node directly (`node node_modules/next/dist/bin/next ...`) because `npx` and
> the usual `.bin` launchers break on Windows when the folder path contains `&`.

## Free API keys

| Key | Where | Notes |
|---|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey | Main reader. The free tier has a small daily limit. |
| `GEMINI_MODEL` | optional | Default `gemini-3.8-flash`. |
| `GROQ_API_KEY` | https://console.groq.com/keys | Backup. Optional, but without it a Gemini 429 just fails. |
| `GROQ_MODEL` | optional | Default `meta-llama/llama-4-scout-17b-16e-instruct`. Pick a **vision** model from Groq's model list so photos work. |

Keys are read only in `src/lib/extract.ts`, which is marked `server-only`, so they never reach the
browser. `.env.local` is git-ignored.

Groq cannot take PDFs, so for the backup a PDF is sent as its text layer. A scanned PDF with no
text layer cannot use the backup: the app says so and suggests uploading it as an image.

## Deploy to Vercel (free)

1. Push the repo to GitHub (check `.env.local` is **not** in it).
2. On https://vercel.com/new import the repo and set **Root Directory** to `web`.
3. Under **Environment Variables** add `GEMINI_API_KEY` (and `GROQ_API_KEY`, plus the model names
   if you changed them).
4. Deploy. The extract function allows up to 60 seconds.

Uploads are capped at **4 MB** because Vercel functions accept request bodies up to 4.5 MB.
Because data lives in `localStorage`, each visitor sees only their own invoices.

## How it fits together

| Path | What it does |
|---|---|
| `src/app/api/extract/route.ts` | `POST /api/extract`: checks type and size, calls the AI, runs the checks, returns JSON. |
| `src/lib/extract.ts` | Gemini call with a response schema, Groq fallback, Zod validation with one retry. |
| `src/lib/schema.ts` | The Zod schema and record types. Strings like `"1,234.50"` are turned into numbers; nothing is guessed. |
| `src/lib/checks.ts` | The checks. Plain code, so they behave the same every time. |
| `src/lib/store.ts` | `localStorage` store with a React hook, seeding, and the time-saved estimate. |
| `src/lib/process.ts` | Browser side of an upload, with the real progress steps. |
| `src/lib/seed.ts` | The 15 seeded invoices. Their warnings come from the same checks. |
| `src/lib/sample-invoices.json` | The 4 samples and their stored answers. |
| `scripts/make_samples.py` | Draws the sample files in `public/samples` from that JSON. |
| `src/app/*/page.tsx` | Landing, Upload, Review, Invoices, Dashboard. |

**Time saved** is an estimate: 5 minutes to type an invoice by hand, minus the time the AI took.
The tooltip in the header says so.

**Send to QuickBooks** is a mock. It is labelled "(demo)" and only shows a message.

## Tested so far

- `npm run typecheck`, `npm run lint` and `npm run build` pass.
- API with no key: samples return stored answers; the maths-error and duplicate samples are flagged;
  a non-invoice file gets 415 and a 5 MB file gets 413, each with a plain message.
- In the browser: Try a sample → Review shows the flag; correcting the total clears it; table,
  filters, dashboard, dark and light themes and a 375 px phone width all render.
- **Not yet tested:** a live Gemini answer and the Groq fallback. The Gemini key available during
  the build had used up its free daily quota (the API returned 429), and no Groq key was set.

## Changing the look

All colours are in one block at the top of `src/app/globals.css` (`--brand`, `--ink`, `--paper`, `--sand`, `--stone`, `--line`), with a matching `.dark` block below it. Change a value there and every page follows. The fonts are set in `src/app/layout.tsx` (Hanken Grotesk for text, IBM Plex Mono for labels and numbers).

The style takes ramp.com as its reference: a white page, warm near-black text, one lime colour kept for the main button only, thin grey borders, and small mono labels for figures. Only the pattern is borrowed. No logo, text or images come from that site.
