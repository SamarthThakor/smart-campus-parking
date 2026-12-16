"""Account creation and authentication endpoints."""

import re
from flask import current_app, jsonify, session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .email_verification import consume_code, send_code, validate_recipient
from .http import api, body, csrf, db, fail
from .models import auth_sessions, users
from .security import digest, issue_session, throttle

# Same password work for unknown accounts; never a valid user credential.
_DUMMY_HASH = generate_password_hash("unused-constant-for-timing-only")


def credentials(data, registration=False):
    if set(data) - {"email", "password"}:
        raise ValueError("Only email and password are accepted.")
    email, password = data.get("email"), data.get("password")
    if (
        not isinstance(email, str)
        or len(email) > 255
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    ):
        raise ValueError("Enter a valid email address.")
    minimum = 12 if registration else 1
    if not isinstance(password, str) or not minimum <= len(password) <= 128:
        raise ValueError(f"Password must contain {minimum} to 128 characters.")
    return email.lower(), password


@api.get("/api/auth/csrf")
def token():
    return jsonify(csrf_token=csrf())


@api.post("/api/auth/register")
def register():
    data = body()
    verify = current_app.config["EMAIL_VERIFICATION_REQUIRED"]
    code = data.pop("code", None) if verify else None
    email, password = credentials(data, registration=True)
    if verify:
        validate_recipient(email, "registration")
    limited = throttle(email)
    if limited:
        return limited
    if verify and code is None:
        with db().connect() as conn:
            if conn.scalar(select(users.c.user_id).where(users.c.email == email)) is not None:
                return fail("Email already registered.", 409)
        return send_code(email, "registration")
    password_hash = generate_password_hash(password)
    try:
        with db().begin() as conn:
            if verify and not consume_code(conn, email, "registration", code):
                return fail("The code is invalid or expired. Check it or request a new code.")
            result = conn.execute(
                users.insert().values(
                    email=email, password_hash=password_hash, role="student"
                )
            )
            uid = result.inserted_primary_key[0]
    except IntegrityError:
        return fail("Email already registered.", 409)
    return jsonify(user_id=uid), 201


@api.post("/api/auth/login")
def login():
    email, password = credentials(body())
    limited = throttle(email)
    if limited:
        return limited
    with db().connect() as conn:
        row = (
            conn.execute(select(users).where(users.c.email == email)).mappings().first()
        )
    valid = check_password_hash(row["password_hash"] if row else _DUMMY_HASH, password)
    if row is None or not valid:
        return fail("Invalid email or password.", 401)
    # Revoke any existing session represented by this browser before replacing it.
    previous = session.get("auth_token")
    if previous:
        with db().begin() as conn:
            conn.execute(
                auth_sessions.delete().where(
                    auth_sessions.c.token_hash == digest(previous)
                )
            )
    if not issue_session(row["user_id"], row["password_hash"]):
        session.clear()
        return fail("Account changed. Sign in again with your current password.", 401)
    return jsonify(user_id=row["user_id"], role=row["role"], csrf_token=csrf())


@api.post("/api/auth/logout")
def logout():
    with db().begin() as conn:
        conn.execute(
            auth_sessions.delete().where(
                auth_sessions.c.token_hash == digest(session["auth_token"])
            )
        )
    session.clear()
    return "", 204
