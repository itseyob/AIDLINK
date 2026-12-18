import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", str(BASE_DIR / "instance" / "aidlink.db")))
CATEGORIES = ("Food", "Money", "Clothes")
STATUSES = ("Open", "Completed")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-before-public-deployment")


def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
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


def analyze_with_ai(item):
    """Use Groq when configured; otherwise return a clearly labelled demo result."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    if key:
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=key,
                base_url="https://api.groq.com/openai/v1",
                timeout=25.0,
            )
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You assist a community aid platform. Do not approve requests "
                            "or claim anyone is verified. Return valid JSON with exactly "
                            "these string keys: summary, category, missing_info, donors, "
                            "next_steps. Category must be Food, Money, or Clothes. Do not "
                            "invent facts. Give practical, safe next steps."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Category: {item['category']}\nLocation: {item['location']}\n"
                            f"Description: {item['description']}"
                        ),
                    },
                ],
                temperature=0.3,
                response_format={"type": "json_object"},
            )
            data = json.loads(response.choices[0].message.content or "{}")
            required = ("summary", "category", "missing_info", "donors", "next_steps")
            if not all(isinstance(data.get(k), str) and data[k].strip() for k in required):
                raise ValueError("AI response was incomplete.")
            if data["category"] not in CATEGORIES:
                data["category"] = item["category"]
            data["_demo"] = False
            return data
        except Exception:
            # Do not expose provider errors or private configuration to visitors.
            pass

    missing = []
    if len(item["description"]) < 40:
        missing.append("More detail about the situation and number of people")
    missing.extend(["A safe contact method", "The specific quantity or amount needed"])
    donors = {
        "Food": "Local restaurants, hotels, food banks, and community organizations",
        "Money": "Individual donors and trusted community organizations",
        "Clothes": "Clothing stores, schools, and community centers",
    }
    return {
        "summary": (
            f"This request is for {item['category'].lower()} assistance. "
            "Please review the description and confirm the details with the requester."
        ),
        "category": item["category"],
        "missing_info": "; ".join(missing),
        "donors": donors[item["category"]],
        "next_steps": (
            "1. Confirm the request details with the requester. "
            "2. Contact suitable local donor groups. "
            "3. Agree on a safe handover and update the request status."
        ),
        "_demo": True,
    }


@app.context_processor
def inject_globals():
    return {"current_year": datetime.now().year}


@app.route("/")
def dashboard():
    with get_db() as conn:
        stats = {
            "total": conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
            "open": conn.execute("SELECT COUNT(*) FROM requests WHERE status='Open'").fetchone()[0],
            "completed": conn.execute("SELECT COUNT(*) FROM requests WHERE status='Completed'").fetchone()[0],
        }
        recent = conn.execute("SELECT * FROM requests ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("dashboard.html", stats=stats, recent=recent)


@app.route("/requests")
def requests_page():
    search = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "")
    status = request.args.get("status", "")
    query = "SELECT * FROM requests WHERE 1=1"
    params = []
    if search:
        query += " AND (full_name LIKE ? OR location LIKE ? OR description LIKE ?)"
        term = f"%{search}%"
        params.extend([term, term, term])
    if category in CATEGORIES:
        query += " AND category=?"
        params.append(category)
    if status in STATUSES:
        query += " AND status=?"
        params.append(status)
    query += " ORDER BY id DESC"
    with get_db() as conn:
        items = conn.execute(query, params).fetchall()
    return render_template(
        "requests.html", items=items, q=search, selected_category=category,
        selected_status=status, categories=CATEGORIES, statuses=STATUSES
    )


@app.route("/requests/new", methods=["GET", "POST"])
def new_request():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        category = request.form.get("category", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()
        error = None
        if not name or len(name) > 100:
            error = "Enter a name (maximum 100 characters)."
        elif category not in CATEGORIES:
            error = "Choose Food, Money, or Clothes."
        elif not location or len(location) > 120:
            error = "Enter a location (maximum 120 characters)."
        elif len(description) < 10 or len(description) > 2000:
            error = "Description must be between 10 and 2,000 characters."
        if error:
            flash(error, "error")
            return render_template("new_request.html"), 400
        with get_db() as conn:
            cur = conn.execute(
                """INSERT INTO requests
                   (full_name, category, location, description, status, date_submitted)
                   VALUES (?, ?, ?, ?, 'Open', ?)""",
                (name, category, location, description, datetime.now().strftime("%Y-%m-%d %H:%M")),
            )
            new_id = cur.lastrowid
        flash("Your request has been submitted.", "success")
        return redirect(url_for("request_detail", request_id=new_id))
    return render_template("new_request.html")


@app.route("/requests/<int:request_id>")
def request_detail(request_id):
    with get_db() as conn:
        item = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    if item is None:
        flash("That request could not be found.", "error")
        return redirect(url_for("requests_page"))
    return render_template("detail.html", item=item)


@app.route("/requests/<int:request_id>/status", methods=["POST"])
def change_status(request_id):
    status = request.form.get("status", "")
    if status not in STATUSES:
        flash("Choose a valid status.", "error")
    else:
        with get_db() as conn:
            conn.execute("UPDATE requests SET status=? WHERE id=?", (status, request_id))
        flash("Request status updated.", "success")
    return redirect(url_for("request_detail", request_id=request_id))


@app.route("/requests/<int:request_id>/analyze", methods=["POST"])
def analyze_request(request_id):
    with get_db() as conn:
        item = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    if item is None:
        flash("That request could not be found.", "error")
        return redirect(url_for("requests_page"))
    result = analyze_with_ai(item)
    with get_db() as conn:
        conn.execute(
            """UPDATE requests SET ai_summary=?, ai_category=?, ai_missing_info=?,
               ai_donors=?, ai_next_steps=? WHERE id=?""",
            (result["summary"], result["category"], result["missing_info"],
             result["donors"], result["next_steps"], request_id),
        )
    if result["_demo"]:
        flash("Demo analysis shown. Add GROQ_API_KEY in your hosting environment to enable live AI.", "info")
    else:
        flash("AI analysis completed.", "success")
    return redirect(url_for("request_detail", request_id=request_id))


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
