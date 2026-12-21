# AidLink Web deployment notes

## Render service

Use these settings for the web service:

- Branch: `aidlink-web-version`
- Root directory: `Aidlink Web`
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`

## Environment variables

Set these in Render's Environment tab. Keep secrets out of GitHub.

- `SECRET_KEY`: a long, random secret used to sign login sessions. Render can generate this.
- `COOKIE_SECURE`: `true` for the HTTPS Render site.
- `ADMIN_EMAIL`: email address for the first administrator account.
- `ADMIN_PASSWORD`: initial administrator password, at least 12 characters.
- `GROQ_API_KEY`: optional Groq key for live AI request analysis.
- `GROQ_MODEL`: optional model override; defaults to `openai/gpt-oss-20b`.

The administrator account is created automatically at startup when ADMIN_EMAIL and ADMIN_PASSWORD are set and no account with that email exists. After creating the account, use the normal sign-in page. Never share the administrator password.

## Database and demo safety

The default SQLite database is stored under `Aidlink Web/instance/aidlink.db`. A free Render filesystem may be temporary. Treat the hosted version as a demonstration unless a persistent database or managed database has been configured. Do not enter real sensitive personal information into a public demo.

The application has account roles, password hashing, session cookies, CSRF checks and role-based route permissions. It does not yet include email verification, password recovery, identity verification, abuse reporting or a complete privacy/contact workflow. Review these before inviting the public to use the platform.

AI output is assistance for human review only. It must not be used as proof that a request or donor is genuine, or as an automatic eligibility decision.

## Local run

From this directory:

```bash
python -m pip install -r requirements.txt
python app.py
```

For local administrator setup, set ADMIN_EMAIL, ADMIN_PASSWORD and SECRET_KEY in your local environment before starting the app.
