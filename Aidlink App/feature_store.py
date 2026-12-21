"""Persistent feature services for the AidLink desktop application.

Uses the existing SQLite database and additive migrations only.
"""
import csv
import io
import sqlite3
from datetime import datetime

DB_FILE = "aidlink.db"

def _connect():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_features():
    conn = _connect()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS request_status_history (
      id INTEGER PRIMARY KEY AUTOINCREMENT, request_id INTEGER NOT NULL,
      old_status TEXT, new_status TEXT NOT NULL, changed_by INTEGER,
      note TEXT DEFAULT '', created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS notifications (
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      title TEXT NOT NULL, body TEXT NOT NULL, is_read INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS contributions (
      id INTEGER PRIMARY KEY AUTOINCREMENT, donor_user_id INTEGER NOT NULL,
      request_id INTEGER NOT NULL, contribution_type TEXT NOT NULL,
      details TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Offered',
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS campaigns (
      id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
      category TEXT NOT NULL, location TEXT NOT NULL, description TEXT NOT NULL,
      target_amount REAL DEFAULT 0, raised_amount REAL DEFAULT 0,
      status TEXT NOT NULL DEFAULT 'Active', created_by INTEGER,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS activity_log (
      id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER,
      action TEXT NOT NULL, details TEXT DEFAULT '', created_at TEXT NOT NULL
    );
    """)
    conn.commit()
    conn.close()

def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def log_activity(actor_id, action, details=""):
    conn=_connect()
    conn.execute("INSERT INTO activity_log(actor_id,action,details,created_at) VALUES(?,?,?,?)",
                 (actor_id, action[:100], details[:1000], _now()))
    conn.commit(); conn.close()

def notify(user_id, title, body):
    if not user_id: return
    conn=_connect()
    conn.execute("INSERT INTO notifications(user_id,title,body,created_at) VALUES(?,?,?,?)",
                 (user_id,title[:160],body[:1000],_now()))
    conn.commit(); conn.close()

def notifications_for(user_id):
    conn=_connect()
    rows=conn.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100",(user_id,)).fetchall()
    conn.close(); return [dict(x) for x in rows]

def mark_notifications_read(user_id):
    conn=_connect(); conn.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(user_id,))
    conn.commit(); conn.close()

def set_request_status(request_id, new_status, actor_id=None, note=""):
    allowed={"Open","Under Review","Approved","Matched","Completed","Rejected"}
    if new_status not in allowed: raise ValueError("Choose a valid request status.")
    conn=_connect()
    row=conn.execute("SELECT status,user_id FROM requests WHERE id=?",(request_id,)).fetchone()
    if not row: conn.close(); raise ValueError("Request not found.")
    old=row["status"]
    conn.execute("UPDATE requests SET status=? WHERE id=?",(new_status,request_id))
    conn.execute("INSERT INTO request_status_history(request_id,old_status,new_status,changed_by,note,created_at) VALUES(?,?,?,?,?,?)",
                 (request_id,old,new_status,actor_id,note[:500],_now()))
    conn.commit(); conn.close()
    if row["user_id"]:
        notify(row["user_id"],"Request status updated",f"Request #{request_id}: {old} → {new_status}.")
    log_activity(actor_id,"request_status",f"Request #{request_id}: {old} -> {new_status}")
    
def request_history(request_id):
    conn=_connect()
    rows=conn.execute("SELECT * FROM request_status_history WHERE request_id=? ORDER BY id",(request_id,)).fetchall()
    conn.close(); return [dict(x) for x in rows]

def add_contribution(donor_user_id, request_id, contribution_type, details=""):
    """Create an offer from a signed-in donor for an eligible request."""
    if contribution_type not in {"Food", "Money", "Clothes", "Transport", "Other"}:
        raise ValueError("Choose a valid contribution type.")
    details = str(details or "").strip()
    if len(details) > 1000:
        raise ValueError("Offer details must be 1,000 characters or fewer.")
    conn = _connect()
    try:
        donor = conn.execute("SELECT * FROM users WHERE id=?", (donor_user_id,)).fetchone()
        if not donor:
            raise ValueError("Please sign in with a donor account before making an offer.")
        if "role" in donor.keys() and donor["role"] != "donor":
            raise ValueError("Only donor accounts can offer assistance.")
        req = conn.execute("SELECT user_id,status FROM requests WHERE id=?", (request_id,)).fetchone()
        if not req or req["status"] not in {"Open", "Under Review", "Approved", "Matched"}:
            raise ValueError("This request is not currently accepting offers.")
        duplicate = conn.execute(
            "SELECT id FROM contributions WHERE donor_user_id=? AND request_id=? AND status IN ('Offered','Accepted')",
            (donor_user_id, request_id)
        ).fetchone()
        if duplicate:
            raise ValueError("You already have an active offer for this request.")
        cur = conn.execute(
            "INSERT INTO contributions(donor_user_id,request_id,contribution_type,details,created_at) VALUES(?,?,?,?,?)",
            (donor_user_id, request_id, contribution_type, details, _now())
        )
        cid = cur.lastrowid
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    notify(req["user_id"], "A donor offered assistance",
           f"A donor has offered {contribution_type.lower()} for request #{request_id}.")
    log_activity(donor_user_id, "contribution_offer", f"Offer #{cid} for request #{request_id}")
    return cid

def contributions_for(user_id=None):
    conn = _connect()
    if user_id is None:
        rows = conn.execute("""SELECT c.*,u.full_name AS donor_name FROM contributions c
          LEFT JOIN users u ON u.id=c.donor_user_id ORDER BY c.id DESC""").fetchall()
    else:
        rows = conn.execute("SELECT * FROM contributions WHERE donor_user_id=? ORDER BY id DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(x) for x in rows]

def offers_for_requester(requester_user_id):
    """Return offers only for requests owned by this requester."""
    conn = _connect()
    rows = conn.execute("""SELECT c.id,c.request_id,c.contribution_type,c.details,c.status,c.created_at,
        u.full_name AS donor_name
        FROM contributions c
        JOIN requests r ON r.id=c.request_id
        LEFT JOIN users u ON u.id=c.donor_user_id
        WHERE r.user_id=? ORDER BY c.id DESC""", (requester_user_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def review_contribution(contribution_id, requester_user_id, decision):
    """Allow only the owner of the linked request to accept or decline an offer."""
    if decision not in {"Accepted", "Declined"}:
        raise ValueError("Choose Accept or Decline.")
    conn = _connect()
    row = conn.execute("""SELECT c.donor_user_id,c.request_id,c.status,r.user_id
        FROM contributions c JOIN requests r ON r.id=c.request_id WHERE c.id=?""",
        (contribution_id,)).fetchone()
    if not row or row["user_id"] != requester_user_id:
        conn.close()
        raise ValueError("This offer does not belong to one of your requests.")
    if row["status"] not in {"Offered", "Accepted", "Declined"}:
        conn.close()
        raise ValueError("This offer can no longer be reviewed.")
    conn.execute("UPDATE contributions SET status=? WHERE id=?", (decision, contribution_id))
    conn.commit()
    conn.close()
    notify(row["donor_user_id"], "Your assistance offer was reviewed",
           f"Your offer for request #{row['request_id']} was {decision.lower()}.")
    log_activity(requester_user_id, "contribution_review",
                 f"Offer #{contribution_id} was {decision.lower()}")

def create_campaign(title,category,location,description,target=0,created_by=None):
    if category not in {"Food","Money","Clothes"}: raise ValueError("Invalid campaign category.")
    if not title.strip() or not location.strip() or len(description.strip())<10:
        raise ValueError("Enter a title, location and a description of at least 10 characters.")
    target=float(target or 0)
    if target<0: raise ValueError("Target cannot be negative.")
    conn=_connect()
    cur=conn.execute("INSERT INTO campaigns(title,category,location,description,target_amount,created_by,created_at) VALUES(?,?,?,?,?,?,?)",
      (title.strip()[:140],category,location.strip()[:120],description.strip()[:2000],target,created_by,_now()))
    conn.commit(); cid=cur.lastrowid; conn.close()
    log_activity(created_by,"campaign_created",f"Campaign #{cid}: {title}")
    return cid

def campaigns(active_only=False):
    conn=_connect()
    sql="SELECT * FROM campaigns"+(" WHERE status='Active'" if active_only else "")+" ORDER BY id DESC"
    rows=conn.execute(sql).fetchall(); conn.close(); return [dict(x) for x in rows]

def stats():
    conn=_connect()
    result={}
    for key,sql in {
      "requests":"SELECT COUNT(*) FROM requests",
      "open_requests":"SELECT COUNT(*) FROM requests WHERE status IN ('Open','Under Review','Approved','Matched')",
      "completed":"SELECT COUNT(*) FROM requests WHERE status='Completed'",
      "donors":"SELECT COUNT(*) FROM donors",
      "users":"SELECT COUNT(*) FROM users",
      "offers":"SELECT COUNT(*) FROM contributions",
      "campaigns":"SELECT COUNT(*) FROM campaigns WHERE status='Active'"
    }.items(): result[key]=conn.execute(sql).fetchone()[0]
    result["by_category"]={r["category"]:r["n"] for r in conn.execute("SELECT category,COUNT(*) n FROM requests GROUP BY category")}
    conn.close(); return result

def export_requests_csv():
    conn=_connect()
    rows=conn.execute("SELECT id,category,location,description,status,date_submitted FROM requests ORDER BY id DESC").fetchall()
    conn.close()
    out=io.StringIO(newline="")
    writer=csv.writer(out); writer.writerow(["Request ID","Category","Location","Description","Status","Submitted"])
    writer.writerows([tuple(r) for r in rows])
    return "\\ufeff"+out.getvalue()

def activity(limit=50):
    conn=_connect()
    rows=conn.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT ?",(limit,)).fetchall()
    conn.close(); return [dict(x) for x in rows]
