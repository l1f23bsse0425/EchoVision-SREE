"""
Version 1.0 Authentication Service (EV-1 Register, EV-2 Login).
Note: Intentionally stores passwords as plain text in v1.0 so that the
EV-23 corrective maintenance task (password hashing & stronger validation)
can be properly applied and tracked in Sprint 3.
"""
import secrets
from db import get_connection


def register_user(name, email, password, db_path=None):
    name = (name or "").strip()
    email = (email or "").strip().lower()
    password = password or ""

    if not name or not email or not password:
        return False, {"error": "Name, email, and password are required."}
    if len(password) < 8:
        return False, {"error": "Password must be at least 8 characters long."}

    conn = get_connection(db_path)
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return False, {"error": "This email is already registered."}

        cur = conn.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, password),  # v1.0 fault fixed later in EV-23
        )
        conn.commit()
        return True, {
            "id": cur.lastrowid,
            "name": name,
            "email": email,
            "message": f"Account created successfully for {name}.",
        }
    finally:
        conn.close()


def login_user(email, password, db_path=None):
    email = (email or "").strip().lower()
    password = password or ""

    if not email or not password:
        return False, {"error": "Please enter both email and password."}

    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, name, email, password FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if not row or row["password"] != password:
            return False, {"error": "Invalid email or password."}

        token = secrets.token_hex(24)
        conn.execute(
            "INSERT INTO sessions (token, user_id) VALUES (?, ?)",
            (token, row["id"]),
        )
        conn.commit()
        return True, {
            "token": token,
            "user": {"id": row["id"], "name": row["name"], "email": row["email"]},
            "message": f"Welcome back, {row['name']}.",
        }
    finally:
        conn.close()


def get_user_by_token(token, db_path=None):
    if not token:
        return None
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            """SELECT u.id, u.name, u.email
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token = ?""",
            (token,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def logout_user(token, db_path=None):
    if not token:
        return
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
    finally:
        conn.close()
