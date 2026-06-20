# AuthApp -- Flask + SQLite Authentication Demo

A simple web application demonstrating user registration, login, session management,
and admin functionality using Flask and SQLite.

---

## Features

- User sign-up with duplicate-username prevention
- Login / logout with Flask sessions
- Every login attempt (success or failure, real or non-existent username) is logged
- Role-based access: user and admin
- Admin dashboard -- view all users and all login attempts
- Auto-created default admin account on first startup

---

## Default Admin Account

| Field    | Value      |
|----------|------------|
| Username | admin      |
| Password | admin123   |
| Role     | admin      |

---

## Local Setup

### Prerequisites

- Python 3.10+

### Install and Run

    cd flask_auth_app

    # Create a virtual environment (recommended)
    python -m venv venv

    # Activate -- Windows
    venv\Scripts\activate

    # Activate -- macOS / Linux
    source venv/bin/activate

    # Install dependencies
    pip install -r requirements.txt

    # Run (database is initialised automatically on first run)
    python app.py

Open http://localhost:5000 in your browser.

### Environment Variables (optional)

| Variable        | Default       | Description                                      |
|-----------------|---------------|--------------------------------------------------|
| SECRET_KEY      | dev key       | Flask session secret -- change in production     |
| DATABASE_PATH   | auth_app.db   | Path to the SQLite database file                 |
| PORT            | 5000          | Port the dev server listens on                   |
| FLASK_DEBUG     | false         | Set true for debug/auto-reload                   |

---

## Project Structure

    flask_auth_app/
    app.py                  Flask application (routes, DB logic)
    requirements.txt        Python dependencies
    render.yaml             Render deployment config
    README.md
    templates/
        base.html           Shared layout (navbar, flash messages, footer)
        login.html
        signup.html
        dashboard.html      User area
        admin.html          Admin dashboard
    static/
        style.css           All styling

---

## Database Schema

### users

| Column      | Type    | Notes                      |
|-------------|---------|----------------------------|
| id          | INTEGER | Primary key, autoincrement |
| username    | TEXT    | Unique                     |
| password    | TEXT    | Plaintext (demo only)      |
| role        | TEXT    | admin or user              |
| created_at  | TEXT    | UTC timestamp              |

### login_attempts

| Column            | Type    | Notes                              |
|-------------------|---------|------------------------------------|
| id                | INTEGER | Primary key, autoincrement         |
| username_entered  | TEXT    | Exactly what the user typed        |
| user_id           | INTEGER | FK to users.id, nullable           |
| success           | INTEGER | 1 = success, 0 = failure           |
| ip_address        | TEXT    | Client IP                          |
| user_agent        | TEXT    | Browser / client string            |
| attempted_at      | TEXT    | UTC timestamp                      |

---

## Deployment on Render

1. Push this project to a GitHub or GitLab repository.
2. Go to https://dashboard.render.com and click New > Web Service.
3. Connect your repository.
4. Render will auto-detect render.yaml. Review the settings and click Create Web Service.
5. Render automatically:
   - Runs: pip install -r requirements.txt
   - Starts the app with: gunicorn app:app
   - Generates a random SECRET_KEY

NOTE: Render free tier uses an ephemeral filesystem -- the SQLite database will reset
on each deploy. For a persistent database, attach a Render Disk or migrate to PostgreSQL.

### Manual Render Config (without render.yaml)

| Setting       | Value                             |
|---------------|-----------------------------------|
| Runtime       | Python 3                          |
| Build Command | pip install -r requirements.txt   |
| Start Command | gunicorn app:app                  |
| Env Vars      | SECRET_KEY = (generate value)     |

---

## Security Notice

Passwords are stored in plaintext intentionally for this demonstration.
Do NOT use this approach in any real application.
For production, use werkzeug.security.generate_password_hash or a similar hashing library.
