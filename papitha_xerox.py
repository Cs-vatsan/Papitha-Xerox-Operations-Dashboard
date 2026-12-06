"""
Papitha Xerox — Task Manager Web App
-----------------------------------
This is a simple and clean job tracking system built using Flask and SQLite.

Why this project?
This is inspired by real Xerox & eSeva shop workflows where:
- Customers drop jobs (print, binding, lamination, online application)
- Shop owner notes customer details
- Job should not be forgotten or delayed
- Need reminders, slip printing, WhatsApp message, etc.

The goal: A small shop also deserves smart software ❤️
 — Srivatsan Vijayakumar,25201171
"""

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    make_response,
)

import sqlite3
import os
import csv
import io
from functools import wraps
from urllib.parse import quote_plus

app = Flask(__name__)
app.secret_key = "change_this_secret_key"  # For flash messages & login session


# ---------------- DATABASE CONNECTION ---------------- #
def get_db_connection():
    """
    Create a fresh connection to SQLite database.
    row_factory → makes rows accessible like dict['column']
    """
    conn = sqlite3.connect("papitha_xerox.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    Initialize database tables.
    - Create jobs table (to store every Xerox / eSeva task)
    - Create users table (for login page)
    - Insert default admin account (username = admin password = admin123)
    """

    conn = get_db_connection()

    # Table to store jobs
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_title TEXT NOT NULL,
            customer_name TEXT,
            phone TEXT,
            job_type TEXT,
            due_date TEXT,
            notes TEXT,
            is_done INTEGER DEFAULT 0
        );
    """
    )

    # Login user table
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
    """
    )

    # Default login account – only inserted if not already present
    conn.execute(
        """
        INSERT OR IGNORE INTO users(username,password)
        VALUES ('admin','admin123');
        """
    )

    conn.commit()
    conn.close()


# ---------------- LOGIN PROTECTION DECORATOR ---------------- #
def login_required(view_func):
    """
    If user not logged in → redirect them to login.
    Like security guard at Papitha Xerox entrance gate 😎
    """
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please login to continue.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapper


# ---------------- LOGIN PAGE ---------------- #
@app.route("/login", methods=["GET", "POST"])
def login():
    """
    Simple login page (username + password).
    No hashing—kept simple intentionally for university assignment demonstration.
    """

    if request.method == "POST":
        username = request.form.get("username").strip()
        password = request.form.get("password").strip()

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? AND password = ?", (username, password)
        ).fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Welcome back! You are logged in.", "success")
            return redirect(url_for("index"))
        else:
            flash("Wrong login details. Try again.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """
    Logout → Clears the session.
    Like locking the shop door and going home 🙂
    """
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("login"))


# ---------------- HOME PAGE (CREATE + VIEW JOBS) ---------------- #
@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    """
    Home Page:
    POST = Add new job
    GET  = Show job list + Search + Filter
    """

    # ----- IF USER SUBMITS NEW JOB FORM ----- #
    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        job_type = request.form.get("job_type", "").strip()
        due_date = request.form.get("due_date", "").strip()
        notes = request.form.get("notes", "").strip()

        if not job_title:
            flash("Job title is required — because without title we don’t know the work 😅", "error")
        else:
            conn = get_db_connection()
            conn.execute(
                """
                INSERT INTO jobs(job_title,customer_name,phone,job_type,due_date,notes,is_done)
                VALUES(?,?,?,?,?,?,0)
            """,
                (job_title, customer_name, phone, job_type, due_date, notes),
            )
            conn.commit()
            conn.close()
            flash("New job added successfully! Saved in Papitha Xerox system 💼", "success")

        return redirect(url_for("index"))

    # ----- SEARCH + FILTER LOGIC FOR JOB LIST ----- #
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "all")

    conn = get_db_connection()
    query = "SELECT * FROM jobs WHERE 1=1"
    params = []

    if search:
        query += """
            AND (
                job_title LIKE ?
                OR customer_name LIKE ?
                OR phone LIKE ?
                OR job_type LIKE ?
            )
        """
        like = f"%{search}%"
        params.extend([like, like, like, like])

    if status == "pending":
        query += " AND is_done = 0"
    elif status == "done":
        query += " AND is_done = 1"

    query += " ORDER BY is_done ASC, id DESC"
    jobs = conn.execute(query, params).fetchall()
    conn.close()

    return render_template("index.html", jobs=jobs)


# ---------------- EDIT PAGE ---------------- #
@app.route("/edit/<int:job_id>", methods=["GET", "POST"])
@login_required
def edit(job_id):
    """
    Editing existing job.
    Example: customer comes and changes document or request urgent.
    """

    conn = get_db_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()

    if not job:
        flash("Job not found — maybe already deleted?", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        job_title = request.form.get("job_title").strip()
        customer_name = request.form.get("customer_name").strip()
        phone = request.form.get("phone").strip()
        job_type = request.form.get("job_type").strip()
        due_date = request.form.get("due_date").strip()
        notes = request.form.get("notes").strip()
        is_done = 1 if request.form.get("is_done") == "on" else 0

        conn.execute(
            """
            UPDATE jobs SET job_title=?, customer_name=?, phone=?, job_type=?, due_date=?, notes=?, is_done=?
            WHERE id = ?
            """,
            (job_title, customer_name, phone, job_type, due_date, notes, is_done, job_id),
        )
        conn.commit()
        conn.close()
        flash("Job updated successfully 👍", "success")
        return redirect(url_for("index"))

    conn.close()
    return render_template("edit.html", job=job)


# ---------------- DELETE JOB ---------------- #
@app.route("/delete/<int:job_id>", methods=["POST"])
@login_required
def delete(job_id):
    """Delete job permanently (careful – no trash bin)."""
    conn = get_db_connection()
    conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()
    flash("Job removed from record.", "success")
    return redirect(url_for("index"))


# ---------------- EXPORT AS CSV ---------------- #
@app.route("/export")
@login_required
def export_jobs():
    """
    Export job list as CSV.
    Useful for monthly business record or Excel view.
    """

    conn = get_db_connection()
    jobs = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID","Job Title","Customer","Phone","Job Type","Due Date","Notes","Completed"])

    for j in jobs:
        writer.writerow([j["id"], j["job_title"], j["customer_name"], j["phone"],
                         j["job_type"], j["due_date"], j["notes"], "Yes" if j["is_done"] else "No"])

    resp = make_response(output.getvalue())
    resp.headers["Content-Disposition"] = "attachment; filename=Papitha_Xerox_Jobs.csv"
    resp.headers["Content-Type"] = "text/csv"
    return resp


# ---------------- WHATSAPP MESSAGE ---------------- #
@app.route("/whatsapp/<int:job_id>")
@login_required
def whatsapp(job_id):
    """
    Send WhatsApp message manually when job is ready.
    Opening WhatsApp link with auto-filled message.
    """

    conn = get_db_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()

    if not job:
        flash("Job not found.", "error")
        return redirect(url_for("index"))

    phone = (job["phone"] or "").replace(" ", "")
    if not phone:
        flash("Customer phone number not available.", "error")
        return redirect(url_for("index"))

    msg = f"Hello {job['customer_name']}, your job '{job['job_title']}' at Papitha Xerox is ready for pickup."
    wa_url = f"https://wa.me/{phone}?text={quote_plus(msg)}"
    return redirect(wa_url)


# ---------------- PRINTABLE SLIP ---------------- #
@app.route("/slip/<int:job_id>")
@login_required
def slip(job_id):
    """
    Small slip print – good for handing to customer like courier token.
    """

    conn = get_db_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()

    if not job:
        flash("Job not found.", "error")
        return redirect(url_for("index"))

    return render_template("slip.html", job=job)


# ---------------- RUN APP ---------------- #
if __name__ == "__main__":
    init_db()  # always ensure DB exists
    app.run(debug=True ,port=5001)
