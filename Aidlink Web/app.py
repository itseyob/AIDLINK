import csv
import json
import os
import secrets
import sqlite3
from io import StringIO
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, make_response, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", str(BASE_DIR / "instance" / "aidlink.db")))
CATEGORIES = ("Food", "Money", "Clothes")
STATUSES = ("Open", "In progress", "Completed", "Closed")
ROLES = ("requester", "donor", "admin")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
                  MAX_CONTENT_LENGTH=2 * 1024 * 1024)


def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def init_db():
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('requester','donor','admin')),
          active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS donor_profiles (
          user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
          organization TEXT DEFAULT '', location TEXT NOT NULL DEFAULT '',
          categories TEXT NOT NULL DEFAULT 'Food,Money,Clothes',
          about TEXT DEFAULT '', contact TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS requests (
          id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL,
          category TEXT NOT NULL, location TEXT NOT NULL, description TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'Open', date_submitted TEXT NOT NULL,
          ai_summary TEXT, ai_category TEXT, ai_missing_info TEXT,
          ai_donors TEXT, ai_next_steps TEXT, ai_urgency TEXT, ai_match_terms TEXT, user_id INTEGER REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS help_offers (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
          donor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          message TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Pending',
          created_at TEXT NOT NULL, UNIQUE(request_id, donor_id)
        );
        CREATE TABLE IF NOT EXISTS activity (
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER REFERENCES users(id),
          message TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """)
        # Safe additive migration for databases created by earlier AidLink versions.
        request_columns = columns(conn, "requests")
        if "user_id" not in request_columns:
            conn.execute("ALTER TABLE requests ADD COLUMN user_id INTEGER REFERENCES users(id)")
        if "ai_urgency" not in request_columns:
            conn.execute("ALTER TABLE requests ADD COLUMN ai_urgency TEXT")
        if "ai_match_terms" not in request_columns:
            conn.execute("ALTER TABLE requests ADD COLUMN ai_match_terms TEXT")
        admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if admin_email and admin_password and len(admin_password) >= 12:
            exists = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                    ("AidLink Administrator", admin_email, generate_password_hash(admin_password),
                     "admin", now())
                )


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def log_activity(user_id, message):
    with get_db() as conn:
        conn.execute("INSERT INTO activity(user_id,message,created_at) VALUES(?,?,?)",
                     (user_id, message[:240], now()))


def current_user():
    if "user_id" not in session:
        return None
    if not hasattr(g, "user"):
        with get_db() as conn:
            g.user = conn.execute(
                "SELECT id,name,email,role,active,created_at FROM users WHERE id=?",
                (session["user_id"],)
            ).fetchone()
        if g.user is None or not g.user["active"]:
            session.clear()
            g.user = None
    return g.user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please sign in to continue.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user()["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.before_request
def protect_posts():
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "")
        expected = session.get("_csrf_token", "")
        if not expected or not secrets.compare_digest(supplied, expected):
            abort(400, description="The form expired or could not be verified. Refresh and try again.")


@app.context_processor
def inject_globals():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return {"current_year": datetime.now().year, "user": current_user(),
            "csrf_token": session["_csrf_token"]}


def analyze_with_ai(item):
    """Return a structured review. Demo fallback is clearly labelled."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    if key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1", timeout=25.0)
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                messages=[
                    {"role": "system", "content":
                     "You support a community aid coordinator. Treat the request as unverified. "
                     "Never decide eligibility, infer sensitive traits, promise help, or invent facts. "
                     "Return valid JSON with string keys summary, category, urgency, missing_info, "
                     "suggested_donors, match_terms, next_steps. category must be Food, Money, or Clothes. "
                     "urgency must be Low, Normal, or High and explain uncertainty. Keep advice practical."},
                    {"role": "user", "content":
                     f"Category: {item['category']}\nLocation: {item['location']}\n"
                     f"Request details: {item['description'][:1800]}"}
                ],
                temperature=0.2, response_format={"type": "json_object"}
            )
            data = json.loads(response.choices[0].message.content or "{}")
            keys = ("summary", "category", "urgency", "missing_info", "suggested_donors",
                    "match_terms", "next_steps")
            if not all(isinstance(data.get(k), str) and data[k].strip() for k in keys):
                raise ValueError("Incomplete AI response")
            if data["category"] not in CATEGORIES:
                data["category"] = item["category"]
            if data["urgency"] not in ("Low", "Normal", "High"):
                data["urgency"] = "Normal"
            data["_demo"] = False
            return data
        except Exception:
            app.logger.exception("AI analysis failed; using demo guidance")
    donor_map = {
        "Food": "Food banks, local restaurants, hotels and community organizations",
        "Money": "Registered charities and trusted community fundraising groups",
        "Clothes": "Clothing drives, schools, community centers and local retailers"
    }
    return {
        "summary": f"This request is for {item['category'].lower()} assistance in {item['location']}. "
                   "A coordinator should confirm the details directly before arranging support.",
        "category": item["category"], "urgency": "Normal",
        "missing_info": "Confirm quantity or amount, timing, household needs and a safe contact method.",
        "suggested_donors": donor_map[item["category"]],
        "match_terms": f"{item['category']}; {item['location']}; community support",
        "next_steps": "Confirm the request with the requester; contact suitable local helpers; "
                      "agree on a safe handover; update the request status.",
        "_demo": True
    }


@app.route("/")
def home():
    with get_db() as conn:
        stats = {
            "total": conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
            "open": conn.execute("SELECT COUNT(*) FROM requests WHERE status IN ('Open','In progress')").fetchone()[0],
            "donors": conn.execute("SELECT COUNT(*) FROM users WHERE role='donor' AND active=1").fetchone()[0]
        }
        recent = conn.execute(
            "SELECT id,category,location,description,status,date_submitted FROM requests "
            "WHERE status IN ('Open','In progress') ORDER BY id DESC LIMIT 3"
        ).fetchall()
    return render_template("landing.html", stats=stats, recent=recent)


@app.route("/dashboard")
@login_required
def dashboard():
    u = current_user()
    with get_db() as conn:
        if u["role"] == "donor":
            stats = {
                "total": conn.execute("SELECT COUNT(*) FROM help_offers WHERE donor_id=?", (u["id"],)).fetchone()[0],
                "open": conn.execute("SELECT COUNT(*) FROM help_offers WHERE donor_id=? AND status='Pending'", (u["id"],)).fetchone()[0],
                "completed": conn.execute("SELECT COUNT(*) FROM help_offers WHERE donor_id=? AND status='Accepted'", (u["id"],)).fetchone()[0]
            }
            recent = conn.execute(
                "SELECT o.id AS offer_id,o.status AS status,o.created_at,r.id,r.category,r.location,r.status AS request_status,r.description "
                "FROM help_offers o JOIN requests r ON r.id=o.request_id WHERE o.donor_id=? "
                "ORDER BY o.id DESC LIMIT 5", (u["id"],)
            ).fetchall()
        elif u["role"] == "admin":
            stats = {
                "total": conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
                "open": conn.execute("SELECT COUNT(*) FROM requests WHERE status IN ('Open','In progress')").fetchone()[0],
                "completed": conn.execute("SELECT COUNT(*) FROM users WHERE active=1").fetchone()[0]
            }
            recent = conn.execute("SELECT * FROM requests ORDER BY id DESC LIMIT 5").fetchall()
        else:
            stats = {
                "total": conn.execute("SELECT COUNT(*) FROM requests WHERE user_id=?", (u["id"],)).fetchone()[0],
                "open": conn.execute("SELECT COUNT(*) FROM requests WHERE user_id=? AND status IN ('Open','In progress')", (u["id"],)).fetchone()[0],
                "completed": conn.execute("SELECT COUNT(*) FROM requests WHERE user_id=? AND status='Completed'", (u["id"],)).fetchone()[0]
            }
            recent = conn.execute("SELECT * FROM requests WHERE user_id=? ORDER BY id DESC LIMIT 5",
                                  (u["id"],)).fetchall()
    return render_template("dashboard.html", stats=stats, recent=recent)


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "requester")
        if not name or len(name) > 90 or "@" not in email or len(email) > 160:
            flash("Enter a valid name and email address.", "error")
        elif role not in ("requester", "donor"):
            flash("Choose a valid account type.", "error")
        elif len(password) < 10:
            flash("Use a password with at least 10 characters.", "error")
        else:
            try:
                with get_db() as conn:
                    cur = conn.execute(
                        "INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                        (name, email, generate_password_hash(password), role, now())
                    )
                    uid = cur.lastrowid
                    if role == "donor":
                        conn.execute("INSERT INTO donor_profiles(user_id,location) VALUES(?,?)",
                                     (uid, request.form.get("location", "").strip()[:120]))
                session.clear()
                session["user_id"] = uid
                log_activity(uid, "Joined AidLink as a " + role)
                flash("Your account is ready. Welcome to AidLink!", "success")
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("An account with that email already exists.", "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as conn:
            account = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if account and account["active"] and check_password_hash(account["password_hash"], password):
            session.clear()
            session["user_id"] = account["id"]
            log_activity(account["id"], "Signed in")
            target = request.args.get("next", "")
            if not target.startswith("/") or target.startswith("//"):
                target = url_for("dashboard")
            return redirect(target)
        flash("Email or password is incorrect, or the account is disabled.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    u = current_user()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name or len(name) > 90:
            flash("Enter a name under 90 characters.", "error")
        else:
            with get_db() as conn:
                conn.execute("UPDATE users SET name=? WHERE id=?", (name, u["id"]))
                if u["role"] == "donor":
                    cats = [c for c in request.form.getlist("categories") if c in CATEGORIES]
                    conn.execute(
                        "UPDATE donor_profiles SET organization=?,location=?,categories=?,about=?,contact=? WHERE user_id=?",
                        (request.form.get("organization", "").strip()[:120],
                         request.form.get("location", "").strip()[:120],
                         ",".join(cats), request.form.get("about", "").strip()[:600],
                         request.form.get("contact", "").strip()[:160], u["id"])
                    )
            flash("Your profile has been updated.", "success")
            return redirect(url_for("profile"))
    with get_db() as conn:
        donor = conn.execute("SELECT * FROM donor_profiles WHERE user_id=?", (u["id"],)).fetchone()
    return render_template("profile.html", donor=donor, categories=CATEGORIES)


@app.route("/requests")
def requests_page():
    q = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "")
    status = request.args.get("status", "")
    sql = ("SELECT r.*,u.name AS account_name FROM requests r LEFT JOIN users u ON u.id=r.user_id "
           "WHERE r.status IN ('Open','In progress')")
    params = []
    if q:
        sql += " AND (r.location LIKE ? OR r.description LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if category in CATEGORIES:
        sql += " AND r.category=?"
        params.append(category)
    if status in ("Open", "In progress"):
        sql += " AND r.status=?"
        params.append(status)
    sql += " ORDER BY r.id DESC"
    with get_db() as conn:
        items = conn.execute(sql, params).fetchall()
    return render_template("requests.html", items=items, q=q, selected_category=category,
                           selected_status=status, categories=CATEGORIES, statuses=("Open", "In progress"))


@app.route("/requests/new", methods=["GET", "POST"])
@roles_required("requester", "admin")
def new_request():
    if request.method == "POST":
        u = current_user()
        name = request.form.get("full_name", "").strip()
        category = request.form.get("category", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()
        if not name or len(name) > 100:
            flash("Enter a name under 100 characters.", "error")
        elif category not in CATEGORIES:
            flash("Choose Food, Money or Clothes.", "error")
        elif not location or len(location) > 120:
            flash("Enter a location under 120 characters.", "error")
        elif len(description) < 10 or len(description) > 2000:
            flash("Description must be between 10 and 2,000 characters.", "error")
        else:
            with get_db() as conn:
                cur = conn.execute(
                    "INSERT INTO requests(full_name,category,location,description,status,date_submitted,user_id) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (name, category, location, description, "Open", now(), u["id"])
                )
                rid = cur.lastrowid
            log_activity(u["id"], f"Submitted request #{rid}")
            flash("Your request has been submitted.", "success")
            return redirect(url_for("request_detail", request_id=rid))
    return render_template("new_request.html")


@app.route("/requests/<int:request_id>")
def request_detail(request_id):
    with get_db() as conn:
        item = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
        offers = conn.execute(
            "SELECT o.*,u.name AS donor_name,dp.organization FROM help_offers o "
            "JOIN users u ON u.id=o.donor_id LEFT JOIN donor_profiles dp ON dp.user_id=u.id "
            "WHERE o.request_id=? ORDER BY o.id DESC", (request_id,)
        ).fetchall()
    if item is None:
        abort(404)
    u = current_user()
    is_owner = bool(u and (u["role"] == "admin" or item["user_id"] == u["id"]))
    can_offer = bool(u and u["role"] in ("donor", "admin") and item["status"] in ("Open", "In progress"))
    return render_template("detail.html", item=item, offers=offers, is_owner=is_owner,
                           can_offer=can_offer, already_offered=bool(u and any(o["donor_id"] == u["id"] for o in offers)))


@app.route("/requests/<int:request_id>/offer", methods=["POST"])
@roles_required("donor", "admin")
def make_offer(request_id):
    u = current_user()
    message = request.form.get("message", "").strip()
    if len(message) < 10 or len(message) > 700:
        flash("Please write a short message of 10 to 700 characters.", "error")
    else:
        try:
            with get_db() as conn:
                item = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
                if not item or item["status"] not in ("Open", "In progress"):
                    flash("This request is no longer accepting offers.", "error")
                    return redirect(url_for("requests_page"))
                conn.execute("INSERT INTO help_offers(request_id,donor_id,message,status,created_at) "
                             "VALUES(?,?,?,'Pending',?)", (request_id, u["id"], message, now()))
            log_activity(u["id"], f"Offered help on request #{request_id}")
            flash("Your offer has been sent to the requester.", "success")
        except sqlite3.IntegrityError:
            flash("You have already offered help on this request.", "info")
    return redirect(url_for("request_detail", request_id=request_id))


@app.route("/offers")
@roles_required("donor", "admin")
def offers():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT o.*,r.category,r.location,r.status AS request_status,r.id AS rid "
            "FROM help_offers o JOIN requests r ON r.id=o.request_id "
            "WHERE o.donor_id=? ORDER BY o.id DESC", (current_user()["id"],)
        ).fetchall()
    return render_template("offers.html", offers=rows)


@app.route("/offers/<int:offer_id>/status", methods=["POST"])
@roles_required("requester", "admin")
def offer_status(offer_id):
    status = request.form.get("status", "")
    if status not in ("Accepted", "Declined"):
        abort(400)
    with get_db() as conn:
        offer = conn.execute(
            "SELECT o.*,r.user_id FROM help_offers o JOIN requests r ON r.id=o.request_id WHERE o.id=?",
            (offer_id,)
        ).fetchone()
        if not offer:
            abort(404)
        if current_user()["role"] != "admin" and offer["user_id"] != current_user()["id"]:
            abort(403)
        conn.execute("UPDATE help_offers SET status=? WHERE id=?", (status, offer_id))
    flash(f"Offer {status.lower()}.", "success")
    return redirect(url_for("request_detail", request_id=offer["request_id"]))


@app.route("/donors")
def donors():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT u.id,u.name,dp.organization,dp.location,dp.categories,dp.about "
            "FROM users u JOIN donor_profiles dp ON dp.user_id=u.id "
            "WHERE u.role='donor' AND u.active=1 ORDER BY u.name"
        ).fetchall()
    return render_template("donors.html", donors=rows)


@app.route("/donors/<int:donor_id>")
def donor_detail(donor_id):
    with get_db() as conn:
        donor = conn.execute(
            "SELECT u.id,u.name,dp.* FROM users u JOIN donor_profiles dp ON dp.user_id=u.id "
            "WHERE u.id=? AND u.role='donor' AND u.active=1", (donor_id,)
        ).fetchone()
    if not donor:
        abort(404)
    return render_template("donor_detail.html", donor=donor)


@app.route("/matches")
@roles_required("donor", "admin")
def matches():
    u = current_user()
    with get_db() as conn:
        profile = conn.execute("SELECT * FROM donor_profiles WHERE user_id=?", (u["id"],)).fetchone()
        offered = {r["request_id"] for r in conn.execute(
            "SELECT request_id FROM help_offers WHERE donor_id=?", (u["id"],)).fetchall()}
        if profile:
            categories = [c for c in profile["categories"].split(",") if c in CATEGORIES]
            if not categories:
                categories = list(CATEGORIES)
            marks = ",".join("?" for _ in categories)
            rows = conn.execute(
                f"SELECT * FROM requests WHERE status IN ('Open','In progress') AND category IN ({marks}) "
                "ORDER BY CASE WHEN lower(location)=lower(?) THEN 0 "
                "WHEN lower(location) LIKE lower(?) THEN 1 ELSE 2 END, id DESC",
                (*categories, profile["location"], f"%{profile['location']}%")
            ).fetchall()
        else:
            rows = []
    scored = []
    for item in rows:
        if item["id"] in offered:
            continue
        score = 50
        reasons = ["Your selected support category"]
        donor_area = (profile["location"] or "").strip().casefold() if profile else ""
        request_area = (item["location"] or "").strip().casefold()
        if donor_area and request_area == donor_area:
            score += 35
            reasons.append("Same area as your donor profile")
        elif donor_area and (donor_area in request_area or request_area in donor_area):
            score += 20
            reasons.append("Location text is similar to your donor profile")
        elif donor_area:
            reasons.append("Different area; check whether you can support it")
        else:
            reasons.append("Add your area to improve location matching")
        if profile and item["category"] in [c.strip() for c in profile["categories"].split(",")]:
            score += 15
        scored.append({"item": item, "score": min(score, 100), "reason": " · ".join(reasons)})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return render_template("matches.html", matches=scored)


@app.route("/admin")
@roles_required("admin")
def admin():
    with get_db() as conn:
        users = conn.execute("SELECT id,name,email,role,active,created_at FROM users ORDER BY id DESC").fetchall()
        requests_list = conn.execute("SELECT id,full_name,category,location,status,date_submitted FROM requests ORDER BY id DESC LIMIT 30").fetchall()
        stats = {"users": len(users), "donors": sum(1 for x in users if x["role"] == "donor"),
                 "requests": conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
                 "offers": conn.execute("SELECT COUNT(*) FROM help_offers").fetchone()[0]}
    return render_template("admin.html", users=users, requests=requests_list, stats=stats)


@app.route("/admin/requests/export.csv")
@roles_required("admin")
def export_requests_csv():
    """Download a CSV copy of request records for authorized administrators."""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Requester", "Category", "Location", "Description",
                     "Status", "Date submitted"])
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id,full_name,category,location,description,status,date_submitted "
            "FROM requests ORDER BY id DESC"
        ).fetchall()
    for row in rows:
        writer.writerow([row["id"], row["full_name"], row["category"], row["location"],
                         row["description"], row["status"], row["date_submitted"]])
    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = 'attachment; filename="aidlink-requests.csv"'
    return response


@app.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@roles_required("admin")
def toggle_user(user_id):
    if user_id == current_user()["id"]:
        flash("You cannot disable your own administrator account.", "error")
    else:
        with get_db() as conn:
            conn.execute("UPDATE users SET active=CASE active WHEN 1 THEN 0 ELSE 1 END WHERE id=?", (user_id,))
        flash("Account access updated.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/requests/<int:request_id>/status", methods=["POST"])
@roles_required("admin")
def admin_request_status(request_id):
    status = request.form.get("status", "")
    if status not in STATUSES:
        abort(400)
    with get_db() as conn:
        conn.execute("UPDATE requests SET status=? WHERE id=?", (status, request_id))
    flash("Request status updated.", "success")
    return redirect(url_for("admin"))


@app.route("/requests/<int:request_id>/status", methods=["POST"])
@login_required
def change_status(request_id):
    status = request.form.get("status", "")
    if status not in STATUSES:
        abort(400)
    with get_db() as conn:
        item = conn.execute("SELECT user_id FROM requests WHERE id=?", (request_id,)).fetchone()
        if not item:
            abort(404)
        if current_user()["role"] != "admin" and item["user_id"] != current_user()["id"]:
            abort(403)
        conn.execute("UPDATE requests SET status=? WHERE id=?", (status, request_id))
    flash("Request status updated.", "success")
    return redirect(url_for("request_detail", request_id=request_id))


@app.route("/requests/<int:request_id>/analyze", methods=["POST"])
@roles_required("requester", "admin")
def analyze_request(request_id):
    with get_db() as conn:
        item = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    if not item:
        abort(404)
    if current_user()["role"] != "admin" and item["user_id"] != current_user()["id"]:
        abort(403)
    result = analyze_with_ai(item)
    with get_db() as conn:
        conn.execute(
            "UPDATE requests SET ai_summary=?,ai_category=?,ai_missing_info=?,ai_donors=?,ai_next_steps=?,ai_urgency=?,ai_match_terms=? WHERE id=?",
            (result["summary"], result["category"], result["missing_info"],
             result["suggested_donors"], result["next_steps"], result["urgency"],
             result["match_terms"], request_id)
        )
    if result["_demo"]:
        flash("Demo guidance generated. Configure GROQ_API_KEY for live AI analysis.", "info")
    else:
        flash("AI review completed. Please verify its suggestions.", "success")
    return redirect(url_for("request_detail", request_id=request_id))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You don't have permission to view this page."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="We couldn't find the page you're looking for."), 404


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400,
                           message=getattr(error, "description", "Please refresh and try again.")), 400


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
