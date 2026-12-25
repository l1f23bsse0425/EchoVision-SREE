"""
Authentication Service — Updated in Sprint 3 (EV-23 Corrective Maintenance).
Fixes v1.0 plain-text password storage using PBKDF2-SHA256 with random salt,
constant-time verification, and stricter registration validation.
"""
import hashlib
import hmac
import re
import secrets
from db import get_connection

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
HASH_PREFIX = "pbkdf2_sha256"
HASH_ITERATIONS = 100_000


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), HASH_ITERATIONS
    ).hex()
    return f"{HASH_PREFIX}${salt}${digest}"


def is_hashed(stored_password):
    return isinstance(stored_password, str) and stored_password.startswith(f"{HASH_PREFIX}$")


def verify_password(password, stored_password):
    if is_hashed(stored_password):
        try:
            _, salt, expected_digest = stored_password.split("$", 2)
        except ValueError:
            return False
        actual = hash_password(password, salt=salt).split("$", 2)[2]
        return hmac.compare_digest(actual, expected_digest)
    # Legacy v1.0 plain-text check (auto-upgraded on login)
    return hmac.compare_digest(password, stored_password or "")


def validate_registration(name, email, password):
    if len(name) < 2:
        return "Full name must be at least 2 characters long."
    if not EMAIL_RE.match(email):
        return "Please enter a valid email address."
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must include at least one letter and one number."
    return None


def register_user(name, email, password, db_path=None):
    name = (name or "").strip()
    email = (email or "").strip().lower()
    password = password or ""

    error = validate_registration(name, email, password)
    if error:
        return False, {"error": error}

    conn = get_connection(db_path)
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return False, {"error": "This email is already registered."}

        pw_hash = hash_password(password)
        cur = conn.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, pw_hash),
        )
        conn.commit()
        return True, {
            "id": cur.lastrowid,
            "name": name,
            "email": email,
            "message": f"Account created securely for {name}.",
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
        if not row or not verify_password(password, row["password"]):
            return False, {"error": "Invalid email or password."}

        # Upgrade any legacy v1.0 plain-text password automatically
        if not is_hashed(row["password"]):
            conn.execute(
                "UPDATE users SET password = ? WHERE id = ?",
                (hash_password(password), row["id"]),
            )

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
