# AidLink: AI Community Assistance Desktop App

A Python/Tkinter desktop application for an IT assignment. AidLink helps organize requests for food, money, and clothes and suggests ways individuals, organizations, and hotels may help.

## Features

- Dashboard with live request totals and category statistics
- Submit requests with input validation
- Search requests by name, location, category, status, or description
- Filter by category and status
- Mark requests as completed, reopen them, or delete them
- Export requests to CSV
- AI request analysis through Groq (summary, missing information, donor suggestions, and next steps)
- Demo fallback if Groq is not configured or the AI service is unavailable
- Local SQLite database

## Requirements

- Python 3.10 or newer
- Internet connection for live AI analysis

## Installation

1. Open a terminal in this folder.
2. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

3. Set your Groq API key as an environment variable named `GROQ_API_KEY`. Do not put the key in source code or commit it to Git.
4. Restart the terminal after setting the environment variable.
5. Start the app:

```bash
python app.py
```

If no key is configured or the service is unavailable, the app uses a clearly marked demo fallback.

## Data and privacy

Request data is stored locally in `aidlink.db`. Keep this database private and do not commit it to a public repository. The application is a classroom prototype: AI suggestions are not verification, approval, or a substitute for human review.

## Keyboard shortcuts

- Ctrl+N: New request
- Ctrl+R: Refresh current screen
- Ctrl+Q: Quit

- Smart donor matching by support category and location similarity
- Dashboard donor count
- Formatted PDF request and donor summary report
- Donor registration and profile directory

## Exporting a PDF report

Open **Find requests** and select **Export PDF**. Choose where to save the report. The report contains request details and a donor directory summary. It does not include private API credentials.

## Classroom demo guide

1. Start with the Dashboard and explain the request and donor totals.
2. Submit a sample Food, Money, or Clothes request.
3. Open Find requests and show search, filters, and request status controls.
4. Open a request by double-clicking its row, then choose Find matching donors.
5. Open Donor network and register a sample donor if the list is empty.
6. Open AI Assist and analyze the sample request.
7. Export a PDF report and show the saved file.

Use fictional sample contact information for classroom demonstrations. Do not enter sensitive personal details.

- One-click backup of the local SQLite database from the Dashboard

## Backing up data

Choose **Back up data** on the Dashboard and select a safe location for the database backup file. Keep the backup private because it contains saved request and donor information.


## Role-based AidLink portal

The desktop app now opens with a role-selection home screen:
- **Requester:** create an account, submit requests, and view requests linked to that account.
- **Donor:** create an account, save a donor profile, and view open requests matching the donor's selected categories.
- **Administrator:** use the existing management dashboard after administrator sign-in.

Requester and donor passwords are stored as salted PBKDF2-SHA256 hashes, not plain text. The first administrator is created through the Administrator sign-in screen on the first local setup. Public self-registration for the administrator role is not available.

The request form includes an optional AI writing helper. It runs in a background thread and can request English or Amharic output when the live Groq service is configured. Always review AI text before submitting. Matching uses category and location similarity; it does not confirm donor availability or verify a request.

The database adds account and ownership columns using non-destructive SQLite migrations. Existing records are retained. Requests created before account ownership was added remain in legacy records and are not automatically assigned to a new user.

## First launch after updating

1. Install dependencies with `python -m pip install -r requirements.txt`.
2. Run `python app.py`.
3. Choose Requester or Donor and create an account, or choose Administrator to create the first local administrator account.
4. Sign in with the account you created.
5. Configure `GROQ_API_KEY` as an environment variable to enable live AI. Without it, the AI service uses its demo fallback.

This remains a classroom prototype. It has not yet had a full Windows GUI test, security review, or production deployment review. Use fictional sample information while testing.


## Additional desktop upgrades in progress

The upgraded branch also includes:
- Additive SQLite tables for request status history, in-app notifications, donor assistance offers, campaigns, and activity records.
- Administrator status transitions: Open, Under Review, Approved, Matched, Completed, and Rejected. Status changes are recorded and notify the account that owns the request.
- Requester status-history view and in-app notifications.
- Donor offer workflow and donor offer history. Offers are recorded as offers, not proof that aid was delivered.
- Campaign creation and listing, plus administrator impact counts for requests, donors, offers, and campaigns.
- A small automated test suite for the new feature-store services. Run it from this folder with `python -m unittest discover -s tests`.

These features are still a classroom prototype. Campaign target amounts are informational only; AidLink does not process payments. Matching is a category/location suggestion, not a verified match. Do not use real sensitive personal data.

The English/Amharic interface is not yet fully translated across every screen. The new UI and database changes also still require a full local Windows test, including login, database migration, AI API setup, and all Tkinter workflows. Back up `aidlink.db` before trying the upgraded branch.
