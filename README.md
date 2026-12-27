# AidLink
**AI-powered community assistance desktop application**

AidLink connects people requesting assistance with donors. The desktop app is built with Python and Tkinter, and stores its data locally using SQLite.

## Run the desktop app

1. Install Python.
2. Open a terminal in this folder.
3. Install the dependencies:

```bash
py -m pip install -r requirements.txt
```

4. Create a file named `.env` in this same folder and add your Groq API key:

```env
GROQ_API_KEY=your_groq_api_key_here
```

5. Start AidLink:

```bash
py app.py
```

The app can still open without a Groq key, but AI-powered features will not be available.

## Main files

| File | Purpose |
|---|---|
| `app.py` | Main desktop application and user interface |
| `database.py` | SQLite database operations |
| `ai_service.py` | Groq-powered AI features |
| `requirements.txt` | Python dependencies |
| `my_ai_app.py` | Separate optional chatbot experiment |

## Data and privacy

The application creates `aidlink.db` locally when it first runs. Keep a backup if you need to preserve local test data. Do not upload your real `.env` file or API key to GitHub. The `.env.example` file is only a template.

AI features send the relevant request details or chatbot conversation messages to Groq when those features are used. Do not enter sensitive personal information into the AI assistant.
