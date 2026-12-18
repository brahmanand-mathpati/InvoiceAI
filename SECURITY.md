# Security Policy

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Use GitHub's private reporting instead: open the repository's **Security** tab and choose
**Report a vulnerability**. Include what you found, how to reproduce it, and what impact you think it has.
You can expect a first reply within a few days.

## Scope

This is a demo project. Things that matter most:

- API keys leaking to the browser, logs or the repository.
- Spreadsheet formula injection getting past the export protection.
- Invoice content being able to run code or scripts in either app.
- Bypassing the Streamlit app's sign-in or its lockout.

## Using the apps safely

- **Do not upload real invoices.** Files are sent to Google Gemini (and Groq in the web app) to be read.
- Keep keys in `.env`, `.streamlit/secrets.toml` or `web/.env.local` only. These are git-ignored.
- If a key is ever exposed, revoke it at once in Google AI Studio or the Groq console, and create a new one.
- A public deployment lets anyone use your AI quota. Set `APP_PASSWORD` for the Streamlit app, and watch usage.
