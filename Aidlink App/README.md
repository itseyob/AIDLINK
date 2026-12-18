# AidLink — AI Community Assistance Desktop App

A Python/Tkinter desktop application that helps connect people who need
assistance (food, money, clothes) with people or organizations willing to help.
Built for an IT assignment.

## Features

- Dashboard with live statistics
- Submit assistance requests with validation
- Browse, search, filter all requests
- Mark completed / reopen / delete requests
- AI analysis via OpenAI (summaries, missing info, donor suggestions, next steps)
- Demo mode when no API key is set
- SQLite storage — data persists between sessions

## Requirements

- Python 3.10 or newer
- Internet connection (only for real AI mode)

## Installation

1. Install dependencies:

```bash
pip install -r requirements.txt