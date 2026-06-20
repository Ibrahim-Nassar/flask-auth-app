import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
    flash,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production-abc123")

DATABASE = os.environ.get("DATABASE_PATH", "auth_app.db")


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    cursor = db.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT    NOT NULL UNIQUE,
            password   TEXT    NOT NULL,
            role       TEXT    NOT NULL DEFAULT 'user',
            created_at TEXT    NOT NULL
        );

        CREATE TABLE IF NOT EXISTS login_attempts (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            username_entered TEXT    NOT NULL,
            password_entered TEXT,
            user_id          INTEGER,
            success          INTEGER NOT NULL DEFAULT 0,
            ip_address       TEXT,
            user_agent       TEXT,
            attempted_at     TEXT    NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
        """
    )

    # Migrate existing database that may not have the password_entered column yet
    try:
        cursor.execute("ALTER TABLE login_attempts ADD COLUMN password_entered TEXT")
        db.commit()
    except sqlite3.OperationalError:
        pass  # Column already exists

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    existing = cursor.execute(
        "SELECT id FROM users WHERE username = 'admin'"
    ).fetchone()
    if not existing:
        cursor.execute(
            "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, ?, ?)",
            ("admin", "admin123", "admin", now),
        )

    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Auth decorators
# ---------------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Access denied: admins only.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            flash("Username and password are required.", "danger")
            return render_template("signup.html")

        db = get_db()
        existing = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()

        if existing:
            flash("Username already taken. Please choose another.", "danger")
            return render_template("signup.html")

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, 'user', ?)",
            (username, password, now),
        )
        db.commit()
        flash("Account created! You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        ip_address = request.remote_addr
        user_agent = request.headers.get("User-Agent", "")
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user and user["password"] == password:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            db.execute(
                """INSERT INTO login_attempts
                   (username_entered, password_entered, user_id, success, ip_address, user_agent, attempted_at)
                   VALUES (?, ?, ?, 1, ?, ?, ?)""",
                (username, password, user["id"], ip_address, user_agent, now),
            )
            db.commit()

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("dashboard"))
        else:
            user_id = user["id"] if user else None
            db.execute(
                """INSERT INTO login_attempts
                   (username_entered, password_entered, user_id, success, ip_address, user_agent, attempted_at)
                   VALUES (?, ?, ?, 0, ?, ?, ?)""",
                (username, password, user_id, ip_address, user_agent, now),
            )
            db.commit()
            flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template(
        "dashboard.html",
        username=session.get("username"),
        role=session.get("role"),
    )


@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    users = db.execute(
        "SELECT id, username, role, created_at FROM users ORDER BY created_at DESC"
    ).fetchall()
    attempts = db.execute(
        """SELECT la.id, la.username_entered, la.password_entered, la.user_id, la.success,
                  la.ip_address, la.user_agent, la.attempted_at,
                  u.username AS resolved_username
           FROM login_attempts la
           LEFT JOIN users u ON la.user_id = u.id
           ORDER BY la.attempted_at DESC"""
    ).fetchall()
    return render_template("admin.html", users=users, attempts=attempts)


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

# Ensure the database schema exists. This runs both for `python app.py` and
# when a WSGI server such as Gunicorn imports the module (`gunicorn app:app`).
init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
