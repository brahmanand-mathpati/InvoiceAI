# Contributing to InvoiceAI

Thanks for your interest. Bug reports, ideas and pull requests are welcome.

## Before you start

- For anything bigger than a small fix, open an issue first so we can agree on the approach.
- Never commit API keys, passwords or real invoices. Copy `web/.env.example` to `web/.env.local`
  for your keys; `.env.local` is git-ignored.

## Set up

Needs Node.js 20 or newer.

```powershell
cd web
npm install
npm run dev
```

The app works without an API key: **Try a sample** uses the bundled invoices.

## Making a change

1. Fork the repository and create a branch from `main`, named after the change
   (for example `fix-date-check` or `add-eur-export`).
2. Keep the change focused: one fix or feature per pull request.
3. Add or update tests when you change behaviour.
4. Run the checks before you open the pull request:

   ```powershell
   cd web
   npm run typecheck
   npm run lint
   npm run build
   ```

5. If you change the guide's content, rebuild it with `python docs\make_docs.py`
   (install its libraries once with `python -m pip install -r docs\requirements.txt`).

## Style

- **TypeScript:** strict types, no `any`. Messages shown to users are plain English sentences. Colours come from the variables at the top of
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
