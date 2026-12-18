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
