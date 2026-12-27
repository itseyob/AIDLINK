"""
database.py
-----------
All SQLite database operations for AidLink.

We keep database logic in its own file so the rest of the app
stays clean. Functions here are simple: create the table,
add a request, read requests, update status, delete.
"""

import sqlite3
import hashlib
import hmac
import secrets
import os
from datetime import datetime

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aidlink.db")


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
    # Campaigns and donor offers. CREATE IF NOT EXISTS keeps existing databases safe.
    cur.execute("""
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            goal_amount REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Active',
            date_created TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS contributions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER NOT NULL,
            donor_name TEXT NOT NULL,
            contribution_type TEXT NOT NULL,
            amount REAL NOT NULL DEFAULT 0,
            item_description TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Pending',
            date_submitted TEXT NOT NULL,
            FOREIGN KEY(campaign_id) REFERENCES campaigns(id)
        )
    """)
    # Add nullable request_id to older contribution databases without data loss.
    cur.execute("PRAGMA table_info(contributions)")
    contribution_columns = [row[1] for row in cur.fetchall()]
    if "request_id" not in contribution_columns:
        cur.execute("ALTER TABLE contributions ADD COLUMN request_id INTEGER")

    # Local accounts use salted PBKDF2 password hashes (never plaintext passwords).
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'requester', 'donor')),
            date_created TEXT NOT NULL
        )
    """)

    # Add campaign_id to older request databases without deleting existing records.
    cur.execute("PRAGMA table_info(requests)")
    request_columns = [row[1] for row in cur.fetchall()]
    if "campaign_id" not in request_columns:
        cur.execute("ALTER TABLE requests ADD COLUMN campaign_id INTEGER")
    if "requester_id" not in request_columns:
        cur.execute("ALTER TABLE requests ADD COLUMN requester_id INTEGER")

    cur.execute("PRAGMA table_info(contributions)")
    contribution_columns = [row[1] for row in cur.fetchall()]
    if "donor_user_id" not in contribution_columns:
        cur.execute("ALTER TABLE contributions ADD COLUMN donor_user_id INTEGER")

    user_columns = [row[1] for row in cur.execute("PRAGMA table_info(users)").fetchall()]
    for column in ("donor_location", "donor_bio", "donor_interests"):
        if column not in user_columns:
            cur.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")

    conn.commit()
    conn.close()


def count_users():
    conn = get_connection()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return count


def create_user(full_name, username, password, role, donor_location='', donor_bio='', donor_interests=''):
    if role not in ("admin", "requester", "donor"):
        raise ValueError("Invalid account role.")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt), 240000).hex()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (full_name, username, password_hash, password_salt, role, date_created, donor_location, donor_bio, donor_interests) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (full_name.strip(), username.strip().lower(), digest, salt, role,
         datetime.now().strftime("%Y-%m-%d %H:%M"), donor_location.strip(),
         donor_bio.strip(), donor_interests.strip())
    )
    user_id = cur.lastrowid
    conn.commit()
    conn.close()
    return user_id


def authenticate_user(username, password):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM users WHERE username = ?",
                       (username.strip().lower(),)).fetchone()
    conn.close()
    if not row:
        return None
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(row["password_salt"]), 240000).hex()
    if not hmac.compare_digest(digest, row["password_hash"]):
        return None
    return {key: row[key] for key in
            ("id", "full_name", "username", "role", "date_created")}


def get_donor_profiles():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(row) for row in conn.execute(
        """SELECT id, full_name, username, donor_location, donor_bio, donor_interests, date_created
           FROM users WHERE role = 'donor' ORDER BY full_name COLLATE NOCASE"""
    ).fetchall()]
    conn.close()
    return rows


def get_users():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(row) for row in conn.execute(
        "SELECT id, full_name, username, role, date_created FROM users ORDER BY id"
    ).fetchall()]
    conn.close()
    return rows


def delete_user(user_id):
    conn = get_connection()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def get_user_requests(user_id):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(row) for row in conn.execute(
        "SELECT * FROM requests WHERE requester_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()]
    conn.close()
    return rows


def get_user_contributions(user_id):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(row) for row in conn.execute(
        """SELECT contributions.*, campaigns.title AS campaign_title
           FROM contributions JOIN campaigns ON campaigns.id = contributions.campaign_id
           WHERE donor_user_id = ? ORDER BY contributions.id DESC""",
        (user_id,)
    ).fetchall()]
    conn.close()
    return rows


def add_request(full_name, category, location, description, campaign_id=None, requester_id=None):
    """Insert a new request and return its new id."""
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cur.execute(
        """INSERT INTO requests
           (full_name, category, location, description, status, date_submitted, campaign_id, requester_id)
           VALUES (?, ?, ?, ?, 'Open', ?, ?, ?)""",
        (full_name, category, location, description, now, campaign_id, requester_id),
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


def has_linked_contribution(req_id):
    """Any donor offer linked to this request locks requester edits."""
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM contributions WHERE request_id = ? LIMIT 1", (req_id,)
    ).fetchone()
    conn.close()
    return row is not None


def update_request(req_id, requester_id, category, location, description, campaign_id=None):
    """Update only the owner's request, and only before any donor offer is linked."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("BEGIN IMMEDIATE")
    linked = cur.execute(
        "SELECT 1 FROM contributions WHERE request_id = ? LIMIT 1", (req_id,)
    ).fetchone()
    if linked:
        conn.rollback()
        conn.close()
        return False
    cur.execute(
        """UPDATE requests SET category = ?, location = ?, description = ?, campaign_id = ?
           WHERE id = ? AND requester_id = ? AND status = 'Open'""",
        (category, location, description, campaign_id, req_id, requester_id)
    )
    changed = cur.rowcount == 1
    conn.commit()
    conn.close()
    return changed


def update_status(req_id, status):
    """Change a request's status ('Open' or 'Completed')."""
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


def get_campaigns():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM campaigns ORDER BY id DESC"
    ).fetchall()]
    conn.close()
    return rows


def add_campaign(title, description, goal_amount):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO campaigns (title, description, goal_amount, date_created) VALUES (?, ?, ?, ?)",
        (title, description, goal_amount, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    campaign_id = cur.lastrowid
    conn.commit()
    conn.close()
    return campaign_id


def add_contribution(campaign_id, donor_name, contribution_type, amount, item_description, note, request_id=None, donor_user_id=None):
    conn = get_connection()
    cur = conn.cursor()
    if campaign_id is None:
        row = cur.execute(
            "SELECT id FROM campaigns WHERE title = 'Direct Request Support' LIMIT 1"
        ).fetchone()
        if row:
            campaign_id = row[0]
        else:
            cur.execute(
                "INSERT INTO campaigns (title, description, goal_amount, date_created) VALUES (?, ?, ?, ?)",
                ("Direct Request Support", "Internal grouping for direct offers to individual requests.", 0,
                 datetime.now().strftime("%Y-%m-%d %H:%M"))
            )
            campaign_id = cur.lastrowid
    cur.execute("""
        INSERT INTO contributions
        (campaign_id, donor_name, contribution_type, amount, item_description, note, date_submitted, request_id, donor_user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (campaign_id, donor_name, contribution_type, amount, item_description,
          note, datetime.now().strftime("%Y-%m-%d %H:%M"), request_id, donor_user_id))
    contribution_id = cur.lastrowid
    conn.commit()
    conn.close()
    return contribution_id


def get_open_requests_for_donors():
    """Return open assistance requests visible to donor accounts."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(row) for row in conn.execute(
        """SELECT id, full_name, category, location, description, date_submitted, campaign_id
           FROM requests WHERE status = 'Open' ORDER BY id DESC"""
    ).fetchall()]
    conn.close()
    return rows


def get_requests_by_campaign(campaign_id):
    """Return requests explicitly linked to one campaign."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM requests WHERE campaign_id = ? ORDER BY id DESC",
        (campaign_id,)
    ).fetchall()]
    conn.close()
    return rows


def get_contributions(campaign_id=None):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    query = """SELECT contributions.*, campaigns.title AS campaign_title,
                      requests.full_name AS request_name,
                      requests.category AS request_category,
                      requests.status AS request_status
               FROM contributions
               JOIN campaigns ON campaigns.id = contributions.campaign_id
               LEFT JOIN requests ON requests.id = contributions.request_id"""
    params = ()
    if campaign_id is not None:
        query += " WHERE contributions.campaign_id = ?"
        params = (campaign_id,)
    query += " ORDER BY contributions.id DESC"
    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()
    return rows


def update_contribution_status(contribution_id, status):
    conn = get_connection()
    conn.execute("UPDATE contributions SET status = ? WHERE id = ?",
                 (status, contribution_id))
    conn.commit()
    conn.close()


def get_campaign_raised(campaign_id):
    conn = get_connection()
    row = conn.execute("""
        SELECT COALESCE(SUM(amount), 0) FROM contributions
        WHERE campaign_id = ? AND contribution_type = 'Money' AND status = 'Approved'
    """, (campaign_id,)).fetchone()
    conn.close()
    return float(row[0] or 0)


def get_campaign_pending(campaign_id):
    """Return the value of money offers awaiting administrator review."""
    conn = get_connection()
    row = conn.execute("""
        SELECT COALESCE(SUM(amount), 0) FROM contributions
        WHERE campaign_id = ? AND contribution_type = 'Money' AND status = 'Pending'
    """, (campaign_id,)).fetchone()
    conn.close()
    return float(row[0] or 0)
