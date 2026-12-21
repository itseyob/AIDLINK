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
    cur.execute("""
        CREATE TABLE IF NOT EXISTS donors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            organization TEXT,
            location TEXT,
            categories TEXT NOT NULL,
            about TEXT,
            contact TEXT,
            date_added TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('requester','donor','admin')),
            preferred_language TEXT NOT NULL DEFAULT 'English',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
    """)
    donor_columns = {row[1] for row in cur.execute("PRAGMA table_info(donors)").fetchall()}
    if "user_id" not in donor_columns:
        cur.execute("ALTER TABLE donors ADD COLUMN user_id INTEGER")
    request_columns = {row[1] for row in cur.execute("PRAGMA table_info(requests)").fetchall()}
    if "user_id" not in request_columns:
        cur.execute("ALTER TABLE requests ADD COLUMN user_id INTEGER")
    conn.commit()
    conn.close()


def add_request(full_name, category, location, description, user_id=None):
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
           (full_name, category, location, description, status, date_submitted, user_id)
           VALUES (?, ?, ?, ?, 'Open', ?, ?)""",
        (full_name, category, location, description, now, user_id),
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

    cur.execute("SELECT COUNT(*) FROM donors")
    stats["donors"] = cur.fetchone()[0]

    conn.close()
    return stats

def add_donor(name, organization, location, categories, about="", contact="", user_id=None):
    """Create a donor profile after validating its public information."""
    name = str(name).strip()
    organization = str(organization).strip()
    location = str(location).strip()
    categories = str(categories).strip()
    about = str(about).strip()
    contact = str(contact).strip()
    if not name or len(name) > 100:
        raise ValueError("Donor name is required and must be 100 characters or fewer.")
    allowed = {"Food", "Money", "Clothes"}
    selected = {item.strip() for item in categories.split(",") if item.strip()}
    if not selected or not selected.issubset(allowed):
        raise ValueError("Choose at least one valid support category.")
    if len(organization) > 140 or len(location) > 120 or len(contact) > 180:
        raise ValueError("One of the donor profile fields is too long.")
    if len(about) > 1200:
        raise ValueError("About text must be 1,200 characters or fewer.")
    conn = get_connection()
    cur = conn.cursor()
    values = (name, organization, location, ", ".join(sorted(selected)), about, contact)
    if user_id is not None:
        existing = cur.execute(
            "SELECT id FROM donors WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,)
        ).fetchone()
    else:
        existing = None
    if existing:
        donor_id = existing[0]
        cur.execute(
            """UPDATE donors SET name=?, organization=?, location=?, categories=?,
               about=?, contact=? WHERE id=? AND user_id=?""",
            values + (donor_id, user_id)
        )
    else:
        cur.execute(
            """INSERT INTO donors
               (name, organization, location, categories, about, contact, date_added, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            values + (datetime.now().strftime("%Y-%m-%d %H:%M"), user_id)
        )
        donor_id = cur.lastrowid
    conn.commit()
    conn.close()
    return donor_id


def get_all_donors():
    """Return donor profiles, newest first."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM donors ORDER BY id DESC")
    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return rows


def get_donor(donor_id):
    """Return a donor profile by its id."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM donors WHERE id = ?", (donor_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None



def get_matching_donors(request_id):
    """Return donors who support the request category, ranked by location fit."""
    request = get_request(request_id)
    if not request:
        return []

    wanted_category = request["category"].strip().casefold()
    wanted_location = request["location"].strip().casefold()
    matches = []

    for donor in get_all_donors():
        supported = {item.strip().casefold() for item in donor["categories"].split(",")}
        if wanted_category not in supported:
            continue

        donor_location = (donor.get("location") or "").strip().casefold()
        same_area = bool(
            wanted_location and donor_location and
            (wanted_location in donor_location or donor_location in wanted_location)
        )
        score = 100 if same_area else 70
        reason = (
            f"Supports {request['category']} and has a matching location."
            if same_area else
            f"Supports {request['category']}; location should be confirmed."
        )
        matches.append({
            **donor,
            "match_score": score,
            "match_reason": reason,
        })

    return sorted(matches, key=lambda item: (-item["match_score"], item["name"].casefold()))


def get_user_by_email(email):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE", (str(email).strip(),)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_user(full_name, email, password_hash, role, preferred_language="English"):
    if role not in ("requester", "donor", "admin"):
        raise ValueError("Invalid account role.")
    conn = get_connection()
    try:
        cur = conn.execute(
            """INSERT INTO users (full_name, email, password_hash, role, preferred_language, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (full_name.strip(), email.strip().lower(), password_hash, role,
             preferred_language if preferred_language in ("English", "Amharic") else "English",
             datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def count_admin_users():
    conn = get_connection()
    count = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
    conn.close()
    return count


def get_user_requests(user_id):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM requests WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_donor_by_user(user_id):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM donors WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_open_requests_for_donor(user_id):
    donor = get_donor_by_user(user_id)
    if not donor:
        return []
    supported = {x.strip().casefold() for x in donor.get("categories", "").split(",")}
    location = (donor.get("location") or "").strip().casefold()
    matches = []
    for request in get_all_requests():
        if request.get("status") != "Open" or request.get("category", "").casefold() not in supported:
            continue
        request_location = (request.get("location") or "").strip().casefold()
        same_area = bool(location and request_location and
                         (location in request_location or request_location in location))
        # Donors see the request details needed to assess fit, not the requester's account name.
        matches.append({**request, "full_name": "AidLink requester", "match_score": 100 if same_area else 70,
                        "match_reason": "Same location and supported category." if same_area
                        else "Supported category; confirm location and availability."})
    return sorted(matches, key=lambda row: (-row["match_score"], row["id"]))



def update_user_request(request_id, user_id, category, location, description):
    """Update a request only when it belongs to the signed-in requester."""
    category = str(category).strip()
    location = str(location).strip()
    description = str(description).strip()
    if category not in ("Food", "Money", "Clothes"):
        raise ValueError("Choose Food, Money, or Clothes.")
    if not location or len(location) > 120:
        raise ValueError("Location is required and must be 120 characters or fewer.")
    if len(description) < 10 or len(description) > 2000:
        raise ValueError("Description must be between 10 and 2,000 characters.")
    conn = get_connection()
    cur = conn.execute(
        """UPDATE requests SET category=?, location=?, description=?
           WHERE id=? AND user_id=? AND status IN ('Open','Under Review')""",
        (category, location, description, request_id, user_id)
    )
    conn.commit()
    changed = cur.rowcount
    conn.close()
    if not changed:
        raise ValueError("This request cannot be edited. It may not belong to you or is no longer editable.")


def cancel_user_request(request_id, user_id):
    """Cancel an owned request without deleting its audit history."""
    conn = get_connection()
    cur = conn.execute(
        """UPDATE requests SET status='Cancelled'
           WHERE id=? AND user_id=? AND status IN ('Open','Under Review')""",
        (request_id, user_id)
    )
    conn.commit()
    changed = cur.rowcount
    conn.close()
    if not changed:
        raise ValueError("This request cannot be cancelled. It may not belong to you or is already being handled.")



def update_user_profile(user_id, full_name, preferred_language):
    full_name = str(full_name).strip()
    if not full_name or len(full_name) > 100:
        raise ValueError("Name is required and must be 100 characters or fewer.")
    if preferred_language not in ("English", "Amharic"):
        preferred_language = "English"
    conn = get_connection()
    cur = conn.execute(
        "UPDATE users SET full_name=?, preferred_language=? WHERE id=? AND is_active=1",
        (full_name, preferred_language, user_id)
    )
    conn.commit()
    changed = cur.rowcount
    conn.close()
    if not changed:
        raise ValueError("Your account could not be updated.")


def change_user_password(user_id, current_password_hash, new_password_hash):
    """Replace a password only when the supplied current hash matches the stored one."""
    conn = get_connection()
    row = conn.execute("SELECT password_hash FROM users WHERE id=? AND is_active=1",
                       (user_id,)).fetchone()
    if not row or row[0] != current_password_hash:
        conn.close()
        raise ValueError("Current password check failed.")
    conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                 (new_password_hash, user_id))
    conn.commit()
    conn.close()


def list_users_for_admin():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id,full_name,email,role,is_active,preferred_language,created_at FROM users ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def set_user_active_for_admin(user_id, is_active, acting_admin_id):
    if int(user_id) == int(acting_admin_id):
        raise ValueError("You cannot deactivate your own signed-in administrator account.")
    conn = get_connection()
    actor = conn.execute("SELECT role,is_active FROM users WHERE id=?", (acting_admin_id,)).fetchone()
    if not actor or actor[0] != "admin" or not actor[1]:
        conn.close()
        raise PermissionError("An active administrator account is required.")
    row = conn.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        conn.close()
        raise ValueError("Account not found.")
    if row[0] == "admin" and not is_active:
        active_admins = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1"
        ).fetchone()[0]
        if active_admins <= 1:
            conn.close()
            raise ValueError("The last active administrator cannot be deactivated.")
    conn.execute("UPDATE users SET is_active=? WHERE id=?", (1 if is_active else 0, user_id))
    conn.commit()
    conn.close()
