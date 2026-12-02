"""Shared JSON contract and request helpers; no domain rules."""

import secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Blueprint, current_app, g, jsonify, request, session
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

api = Blueprint("api", __name__)


@api.before_app_request
def identify_request():
    g.request_id = secrets.token_hex(8)


@api.after_app_request
def identify_response(response):
    response.headers["X-Request-ID"] = getattr(g, "request_id", "unavailable")
    return response


def log_failure(error):
    # Log location and type only: exception messages, SQL and inputs can be private.
    current_app.logger.error(
        "request_id=%s endpoint=%s method=%s error=%s",
        getattr(g, "request_id", "unavailable"), request.endpoint,
        request.method, type(error).__name__,
    )


def fail(message, status=400):
    return jsonify(error=dict(code=status, message=message)), status


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required.")
    return data


def db():
    return current_app.extensions["db"]


def now():
    return current_app.config.get(
        "NOW", lambda: datetime.now(ZoneInfo(current_app.config["CAMPUS_TIMEZONE"]))
    )()


def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)
    return session["csrf"]


@api.app_errorhandler(ValueError)
def invalid(error):
    return fail(str(error))


@api.app_errorhandler(LookupError)
def missing(error):
    return fail(str(error), 404)


@api.app_errorhandler(SQLAlchemyError)
def database_error(error):
    # SQL exception text can contain parameter values. Do not log that payload.
    log_failure(error)
    return fail("Parking data is temporarily unavailable. Please try again shortly.", 503)


@api.app_errorhandler(Exception)
def unexpected_error(error):
    log_failure(error)
    return fail("An unexpected error occurred. Please try again. Reference: "
                + getattr(g, "request_id", "unavailable"), 500)


@api.app_errorhandler(HTTPException)
def http_error(error):
    return fail(error.description, error.code)
