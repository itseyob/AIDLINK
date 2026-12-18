"""
database.py
-----------
All SQLite database operations for AidLink.

We keep database logic in its own file so the rest of the app
stays clean. Functions here are simple: create the table,
add a request, read requests, update status, delete.
"""

import sqlite3
from datetime import datetime

DB_FILE = "aidlink.db"


def get_connection():
    """Return a connection to the SQLite database."""
    return sqlite3.connect(DB_FILE)


def init_db():
    """Create the requests table if it does not exist yet."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open',
            date_submitted TEXT NOT NULL,
            ai_summary TEXT,
            ai_category TEXT,
            ai_missing_info TEXT,
            ai_donors TEXT,
            ai_next_steps TEXT
        )
    """)
    conn.commit()
    conn.close()


def add_request(full_name, category, location, description):
    """Insert a validated request and return its new id."""
    full_name = str(full_name).strip()
    category = str(category).strip()
    location = str(location).strip()
    description = str(description).strip()
    if not full_name or len(full_name) > 100:
        raise ValueError("Name is required and must be 100 characters or fewer.")
    if category not in ("Food", "Money", "Clothes"):
        raise ValueError("Choose Food, Money, or Clothes.")
    if not location or len(location) > 120:
        raise ValueError("Location is required and must be 120 characters or fewer.")
    if len(description) < 10 or len(description) > 2000:
        raise ValueError("Description must be between 10 and 2,000 characters.")
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cur.execute(
        """INSERT INTO requests
           (full_name, category, location, description, status, date_submitted)
           VALUES (?, ?, ?, ?, 'Open', ?)""",
        (full_name, category, location, description, now),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_all_requests():
    """Return every request as a list of dicts (newest first)."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM requests ORDER BY id DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_request(req_id):
    """Return a single request dict by id, or None."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM requests WHERE id = ?", (req_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_status(req_id, status):
    """Change a request's status ('Open' or 'Completed')."""
    if status not in ("Open", "Completed"):
        raise ValueError("Status must be 'Open' or 'Completed'.")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE requests SET status = ? WHERE id = ?", (status, req_id))
    conn.commit()
    conn.close()


def delete_request(req_id):
    """Delete a request permanently."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM requests WHERE id = ?", (req_id,))
    conn.commit()
    conn.close()


def save_ai_analysis(req_id, summary, category, missing_info, donors, next_steps):
    """Store the AI analysis so it is shown again later."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE requests SET
            ai_summary = ?,
            ai_category = ?,
            ai_missing_info = ?,
            ai_donors = ?,
            ai_next_steps = ?
        WHERE id = ?
    """, (summary, category, missing_info, donors, next_steps, req_id))
    conn.commit()
    conn.close()


def get_dashboard_stats():
    """Return counts for the dashboard cards."""
    conn = get_connection()
    cur = conn.cursor()
    stats = {}

    cur.execute("SELECT COUNT(*) FROM requests")
    stats["total"] = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM requests WHERE status = 'Open'")
    stats["open"] = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM requests WHERE status = 'Completed'")
    stats["completed"] = cur.fetchone()[0]

    for cat in ("Food", "Money", "Clothes"):
        cur.execute("SELECT COUNT(*) FROM requests WHERE category = ?", (cat,))
        stats[cat.lower()] = cur.fetchone()[0]

    conn.close()
    return stats