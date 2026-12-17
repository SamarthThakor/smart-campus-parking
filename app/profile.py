import unicodedata
from flask import current_app, g, jsonify, session
from sqlalchemy import select
from .http import api, body, db, fail
from .email_verification import consume_code, send_code, validate_recipient
from .models import users, permits, buildings
from .models import classes, auth_sessions
from werkzeug.security import check_password_hash, generate_password_hash
from .security import throttle


@api.get("/api/me")
def me():
    return jsonify(
        user_id=g.user["user_id"],
        email=g.user["email"],
        display_name=g.user["display_name"],
        role=g.user["role"],
        permit_id=g.user["permit_id"],
    )


@api.patch("/api/me")
def update_profile():
    data = body()
    name = data.get("display_name")
    if set(data) != {"display_name"} or not isinstance(name, str):
        raise ValueError("Only a display name can be changed here.")
    name = name.strip()
    if len(name) > 80 or any(unicodedata.category(c).startswith("C") for c in name):
        raise ValueError("Display name must be at most 80 characters with no control characters.")
    with db().begin() as conn:
        conn.execute(users.update().where(users.c.user_id == g.user["user_id"]).values(display_name=name))
    return jsonify(display_name=name)


@api.post("/api/me/password")
def change_password():
    data = body()
    verify = current_app.config["EMAIL_VERIFICATION_REQUIRED"]
    code = data.pop("code", None) if verify else None
    current, new = data.get("current_password"), data.get("new_password")
    if set(data) != {"current_password", "new_password"}:
        raise ValueError("Provide your current and new passwords only.")
    if not isinstance(current, str) or not 1 <= len(current) <= 128:
        raise ValueError("Enter your current password.")
    if not isinstance(new, str) or not 12 <= len(new) <= 128:
        raise ValueError("New password must contain 12 to 128 characters.")
    limited = throttle(g.user["email"])
    if limited:
        return limited
    if not check_password_hash(g.user["password_hash"], current):
        return fail("Current password is incorrect.", 401)
    if new == current:
        raise ValueError("Choose a password different from your current password.")
    email, binding = g.user["email"], g.user["password_hash"]
    if verify:
        validate_recipient(email, "password")
        if code is None:
            return send_code(email, "password", binding)
    password_hash = generate_password_hash(new)
    with db().begin() as conn:
        if verify and not consume_code(conn, email, "password", code, binding):
            return fail("The code is invalid or expired. Check it or request a new code.")
        # Reject a competing password change instead of overwriting it with stale proof.
        result = conn.execute(users.update().where(
            users.c.user_id == g.user["user_id"],
            users.c.password_hash == g.user["password_hash"],
        ).values(password_hash=password_hash))
        if result.rowcount != 1:
            return fail("Account changed. Sign in again before changing your password.", 409)
        conn.execute(auth_sessions.delete().where(auth_sessions.c.user_id == g.user["user_id"]))
    session.clear()
    return jsonify(message="Password changed. Sign in again with your new password.")


@api.patch("/api/me/permit")
def permit():
    pid = body().get("permit_id")
    with db().begin() as conn:
        if (
            type(pid) is not int
            or conn.execute(
                select(permits.c.permit_id).where(permits.c.permit_id == pid)
            ).first()
            is None
        ):
            raise ValueError("Choose a valid permit.")
        conn.execute(
            users.update()
            .where(users.c.user_id == g.user["user_id"])
            .values(permit_id=pid)
        )
    return jsonify(permit_id=pid)


@api.get("/api/me/export")
def export_data():
    with db().connect() as conn:
        schedule = [
            dict(row)
            for row in conn.execute(
                select(classes).where(classes.c.user_id == g.user["user_id"])
            ).mappings()
        ]
    response = jsonify(
        account={key: g.user[key] for key in ("user_id", "email", "display_name", "role", "permit_id")},
        classes=schedule,
    )
    response.headers["Content-Disposition"] = (
        'attachment; filename="my-parking-data.json"'
    )
    return response


@api.delete("/api/me")
def delete_account():
    if g.user["role"] != "student":
        return fail("Administrator deletion requires an operator review.", 403)
    data = body()
    verify = current_app.config["EMAIL_VERIFICATION_REQUIRED"]
    code = data.pop("code", None) if verify else None
    password = data.get("password")
    if (
        set(data) != {"password"}
        or not isinstance(password, str)
        or not 1 <= len(password) <= 128
    ):
        raise ValueError("Confirm your password.")
    limited = throttle(g.user["email"])
    if limited:
        return limited
    if not check_password_hash(g.user["password_hash"], password):
        return fail("Password confirmation failed.", 401)
    email, binding = g.user["email"], g.user["password_hash"]
    if verify:
        validate_recipient(email, "deletion")
        if code is None:
            return send_code(email, "deletion", binding)
    with db().begin() as conn:
        if verify and not consume_code(conn, email, "deletion", code, binding):
            return fail("The code is invalid or expired. Check it or request a new code.")
        deleted = conn.execute(users.delete().where(
            users.c.user_id == g.user["user_id"],
            users.c.password_hash == binding,
        ))
        if deleted.rowcount != 1:
            return fail("Account changed. Sign in again before deleting your account.", 409)
    session.clear()
    return "", 204


@api.get("/api/buildings")
def building_list():
    with db().connect() as conn:
        return jsonify([dict(x) for x in conn.execute(select(buildings).order_by(buildings.c.building_id)).mappings()])


@api.get("/api/permits")
def permit_list():
    with db().connect() as conn:
        return jsonify([dict(x) for x in conn.execute(select(permits)).mappings()])
