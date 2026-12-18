# InvoiceAI: 2-minute demo script

**Before you start:** run `npm run dev`, open http://localhost:3000 in a fresh browser profile
(so the 15 sample invoices are seeded), and choose light or dark mode. A Gemini key in `.env.local`
makes the "Processed with Gemini" label appear; without one the samples still work and say
"Precomputed sample".

| Time | Do | Say |
|---|---|---|
| 0:00 | Landing page. | "Accounts teams type invoices into spreadsheets by hand. InvoiceAI reads them with an LLM, but it doesn't just trust the LLM." |
| 0:10 | Click **Try a sample**. Point at the steps on the button. | "This office-supplies invoice goes to Gemini. If Gemini hits its free limit, Groq takes over automatically." |
| 0:20 | Review opens. Point at the amber box. | "Plain code checked the maths: subtotal plus tax is 850.30, but the invoice says 880.30. The AI copied the total as printed; the checks caught the overcharge." |
| 0:35 | Point at a confidence badge, then the PDF on the left. | "Every field shows how sure the AI was, and the original is right next to it. Nothing that isn't printed is filled in: missing values stay empty." |
| 0:45 | Change **Total** to `850.30`. | "Fix it and the warning clears straight away." |
| 0:55 | Click **Approve**, then **Send to QuickBooks (demo)**. | "Once approved it could go to the accounting system. Here that's a labelled mock." |
| 1:05 | Go to **Upload**. Click **Process PDF** on the *Marketing invoice, duplicate* sample. | "Duplicates are a common way to pay twice. This one has the same vendor and number as one already saved." |
| 1:15 | Point at "Possible duplicate" in the list. Optionally drag one of your own PDFs onto the drop zone. | "Several files at once, PDFs or phone photos." |
| 1:25 | Go to **Invoices**. Type `nimbus` in search, then click the **Needs review** filter. Open **Export**. | "Search, filter by status, export CSV or JSON. The CSV is protected against spreadsheet formula injection." |
| 1:40 | Go to **Dashboard**. | "Total spend, how long processing takes, what still needs review, where the money goes and which vendors cost the most." |
| 1:50 | Point at the clock in the header. Toggle the theme. | "And the time saved, against about five minutes to type each invoice by hand. Demo only: don't upload real invoices." |
| 2:00 | End. | |

**If something goes wrong live:** a 429 from Gemini without a Groq key shows a plain error on the
upload row. Use the bundled samples, which always work.
