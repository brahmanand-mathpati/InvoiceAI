# Contributing to InvoiceAI

Thanks for your interest. Bug reports, ideas and pull requests are welcome.

## Before you start

- For anything bigger than a small fix, open an issue first so we can agree on the approach.
- Never commit API keys, passwords or real invoices. Use the `.env.example` files as templates;
  `.env`, `.streamlit/secrets.toml` and `web/.env.local` are git-ignored.
- The project has two apps. Say which one your change is for: the **Streamlit app** (project root)
  or the **web app** (`web/`).

## Set up

**Streamlit app** (Python 3.12):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**Web app** (Node.js 20+):

```powershell
cd web
npm install
npm run dev
```

Both apps work without an API key using the bundled samples.

## Making a change

1. Fork the repository and create a branch from `main`, named after the change
   (for example `fix-date-check` or `add-eur-export`).
2. Keep the change focused: one fix or feature per pull request.
3. Add or update tests when you change behaviour.
4. Run the checks before you open the pull request:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q          # Streamlit app
   cd web; npm run typecheck; npm run lint; npm run build   # web app
   ```

5. If you change the guide's content, rebuild it with `.\.venv\Scripts\python.exe docs\make_docs.py`.

## Style

- **Python:** clear names, small functions, type hints. Messages shown to users are plain English sentences.
- **TypeScript:** strict types, no `any`. Colours come from the variables at the top of
  `web/src/app/globals.css`, never hard-coded values.
- **Checks stay in plain code.** The AI only reads invoices. Deciding whether something is wrong is
  done by code that can be tested.
- **Never guess.** If a value is not printed on the invoice, it stays empty.

## Commit messages

Use a short sentence in the imperative mood, for example `Add duplicate check for invoice numbers`.

## Pull requests

Describe what changed and why, how you tested it, and add a screenshot for visible changes.
The template will remind you.

## Code of conduct

By taking part you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
