"""Issue and consume one-time codes sent to an account's email address."""

import hmac
import re
import secrets
import smtplib
import ssl
from email.headerregistry import Address
from email.errors import HeaderParseError
from email.message import EmailMessage

from flask import current_app, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .http import csrf, db, fail, log_failure
from .models import email_codes
from .security import epoch

CODE_SECONDS = 600
RESEND_SECONDS = 60
MAX_ATTEMPTS = 5
TEST_SUFFIXES = {"test", "example", "invalid", "localhost"}
EXAMPLE_DOMAINS = {"example.com", "example.net", "example.org"}


def _digest(*values):
    return hmac.digest(current_app.secret_key.encode(), "\0".join(values).encode(), "sha256").hex()


def _send(recipient, purpose, code):
    config = current_app.config
    message = EmailMessage()
    message["From"] = Address(addr_spec=config["SMTP_FROM"])
    message["To"] = Address(addr_spec=recipient)
    message["Subject"] = "Smart Campus Parking verification code"
    action = {
        "registration": "create your account",
        "password": "change your password",
        "deletion": "permanently delete your account",
    }[purpose]
    message.set_content(
        f"Your code to {action} is {code}. It expires in 10 minutes. "
        "If you did not request it, you can ignore this message."
    )
    with smtplib.SMTP(config["SMTP_HOST"], config["SMTP_PORT"], timeout=5) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(config["SMTP_USERNAME"], config["SMTP_PASSWORD"])
        smtp.send_message(message)


def validate_recipient(email, purpose):
    try:
        domain = Address(addr_spec=email).domain.lower()
    except (ValueError, HeaderParseError):
        raise ValueError("Enter a valid email address.") from None
    parts = domain.split(".")
    if parts[-1] in TEST_SUFFIXES or ".".join(parts[-2:]) in EXAMPLE_DOMAINS:
        if purpose != "registration":
            raise ValueError("This account uses a test email and cannot receive codes. Contact Team 3 for help.")
        raise ValueError("Please use a real email address you can access, such as your Gmail address.")


def send_code(email, purpose, binding=""):
    key = _digest("challenge", purpose, email)
    timestamp = epoch()
    code = f"{secrets.randbelow(1_000_000):06d}"
    binding_hash = _digest(key, csrf(), binding)
    values = dict(
        binding_hash=binding_hash,
        code_hash=_digest(binding_hash, str(timestamp), code),
        issued_at=timestamp, expires_at=timestamp + CODE_SECONDS, attempts_left=MAX_ATTEMPTS,
    )
    with db().begin() as conn:
        conn.execute(email_codes.delete().where(email_codes.c.expires_at <= timestamp))
        updated = conn.execute(email_codes.update().where(
            email_codes.c.key_hash == key,
            email_codes.c.issued_at <= timestamp - RESEND_SECONDS,
        ).values(**values))
        if not updated.rowcount:
            try:
                with conn.begin_nested():
                    conn.execute(email_codes.insert().values(key_hash=key, **values))
            except IntegrityError:
                return fail("Wait at least one minute before requesting another code.", 429)
    try:
        current_app.config.get("EMAIL_CODE_SENDER", _send)(email, purpose, code)
    except (OSError, smtplib.SMTPException) as error:
        log_failure(error)
        return fail("Email is temporarily unavailable. Try requesting a new code in one minute.", 503)
    return jsonify(
        verification_required=True, message="Check your email for a six-digit code."
    ), 202


def consume_code(conn, email, purpose, code, binding=""):
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        return False
    key = _digest("challenge", purpose, email)
    binding_hash = _digest(key, csrf(), binding)
    condition = (email_codes.c.key_hash == key) & (email_codes.c.binding_hash == binding_hash)
    # Reserve an attempt before reading. The write serializes concurrent checks.
    attempt = conn.execute(email_codes.update().where(
        condition, email_codes.c.expires_at > epoch(), email_codes.c.attempts_left > 0,
    ).values(attempts_left=email_codes.c.attempts_left - 1))
    if not attempt.rowcount:
        return False
    expected, issued_at = conn.execute(
        select(email_codes.c.code_hash, email_codes.c.issued_at).where(condition)
    ).one()
    if not hmac.compare_digest(expected, _digest(binding_hash, str(issued_at), code)):
        return False
    # Keep the cooldown even after acceptance, but prevent any replay.
    conn.execute(email_codes.update().where(condition).values(attempts_left=0))
    return True
