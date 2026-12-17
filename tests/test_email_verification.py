from unittest.mock import MagicMock

import pytest

from app.email_verification import _send
from app.models import users
from test_project import app, login, token


@pytest.fixture()
def verification(app):
    sent = []
    clock = [1_800_000_000]
    app.config.update(
        EMAIL_VERIFICATION_REQUIRED=True,
        EMAIL_CODE_SENDER=lambda *mail: sent.append(mail),
        AUTH_CLOCK=lambda: clock[0],
    )
    return sent, clock


def test_registration_requires_email_proof(app, verification):
    sent, _ = verification
    client = app.test_client()
    headers = token(client)
    path = "/api/auth/register"
    account = {"email": "SmartCampusSignupFixture@gmail.com", "password": "NewStudentPassword!"}
    response = client.post(path, json=account, headers=headers)
    assert response.status_code == 202
    recipient, purpose, code = sent[-1]
    assert (recipient, purpose) == ("smartcampussignupfixture@gmail.com", "registration")
    assert code not in response.get_data(as_text=True)
    assert client.post("/api/auth/login", json=account, headers=headers).status_code == 401
    assert client.post(path, json=account, headers=headers).status_code == 429

    other = app.test_client()
    assert other.post(path, json={**account, "code": code}, headers=token(other)).status_code == 400
    assert client.post(path, json={**account, "code": code}, headers=headers).status_code == 201
    assert client.post(path, json={**account, "code": code}, headers=headers).status_code == 400
    assert client.post("/api/auth/login", json=account, headers=headers).json["role"] == "student"


def test_wrong_codes_lock_challenge_and_resend_replaces_it(app, verification, monkeypatch):
    sent, clock = verification
    numbers = iter((123456, 234567, 345678))
    monkeypatch.setattr("app.email_verification.secrets.randbelow", lambda _: next(numbers))
    client = app.test_client()
    headers = token(client)
    path = "/api/auth/register"
    account = {"email": "smartcampusretryfixture@gmail.com", "password": "RetryStudentPassword!"}
    assert client.post(path, json=account, headers=headers).status_code == 202
    first_code = sent[-1][2]
    for _ in range(5):
        assert client.post(path, json={**account, "code": "000000"}, headers=headers).status_code == 400
    assert client.post(path, json={**account, "code": first_code}, headers=headers).status_code == 400
    clock[0] += 60
    assert client.post(path, json=account, headers=headers).status_code == 202
    assert client.post(path, json={**account, "code": first_code}, headers=headers).status_code == 400
    clock[0] += 600
    assert client.post(path, json={**account, "code": sent[-1][2]}, headers=headers).status_code == 400
    assert client.post(path, json=account, headers=headers).status_code == 202
    assert client.post(path, json={**account, "code": sent[-1][2]}, headers=headers).status_code == 201


def use_delivery_fixture(app, old_email):
    email = "smartcampusfixture." + old_email.split("@", 1)[0] + "@gmail.com"
    with app.extensions["db"].begin() as conn:
        conn.execute(users.update().where(users.c.email == old_email).values(email=email))
    return email


@pytest.mark.parametrize("old_email", ["alex@example.test", "jordan@example.test"])
def test_password_change_verifies_both_roles_before_revoking_sessions(app, verification, old_email):
    sent, _ = verification
    email = use_delivery_fixture(app, old_email)
    client, headers = login(app, email)
    other, _ = login(app, email)
    path = "/api/me/password"
    data = {"current_password": "DemoParking123!", "new_password": "ChangedPassword!2026"}
    assert client.post(path, json={**data, "current_password": "incorrect"}, headers=headers).status_code == 401
    assert not sent
    assert client.post(path, json=data, headers=headers).status_code == 202
    assert other.get("/api/me").status_code == 200
    recipient, purpose, code = sent[-1]
    assert (recipient, purpose) == (email, "password")
    assert client.post(path, json={**data, "code": code}, headers=headers).status_code == 200
    assert other.get("/api/me").status_code == 401
    assert client.get("/api/me").status_code == 401
    credentials = {"email": email, "password": data["current_password"]}
    assert client.post("/api/auth/login", json=credentials, headers=token(client)).status_code == 401
    credentials["password"] = data["new_password"]
    assert client.post("/api/auth/login", json=credentials, headers=token(client)).status_code == 200


def test_account_deletion_requires_its_own_code(app, verification, monkeypatch):
    codes = iter((123456, 654321))
    monkeypatch.setattr("app.email_verification.secrets.randbelow", lambda _: next(codes))
    sent, _ = verification
    email = use_delivery_fixture(app, "alex@example.test")
    client, headers = login(app, email)
    other, other_headers = login(app, email)
    password = "DemoParking123!"
    data = {"password": password}
    assert client.delete("/api/me", json={"password": "incorrect"}, headers=headers).status_code == 401
    assert not sent
    assert client.post("/api/me/password", json={
        "current_password": password, "new_password": "ChangedPassword!2026",
    }, headers=headers).status_code == 202
    password_code = sent[-1][2]
    assert client.delete("/api/me", json=data, headers=headers).status_code == 202
    assert sent[-1][:2] == (email, "deletion")
    deletion_code = sent[-1][2]
    assert other.delete("/api/me", json={**data, "code": deletion_code}, headers=other_headers).status_code == 400
    assert client.delete("/api/me", json={**data, "code": password_code}, headers=headers).status_code == 400
    assert other.get("/api/me").status_code == 200
    assert client.delete("/api/me", json={**data, "code": deletion_code}, headers=headers).status_code == 204
    assert client.get("/api/me").status_code == 401
    assert other.get("/api/me").status_code == 401


def test_delivery_failure_keeps_existing_account_usable(app, verification, caplog):
    def unavailable(*_):
        raise OSError("private SMTP response")

    app.config["EMAIL_CODE_SENDER"] = unavailable
    email = use_delivery_fixture(app, "alex@example.test")
    client, headers = login(app, email)
    data = {"current_password": "DemoParking123!", "new_password": "ChangedPassword!2026"}
    response = client.post("/api/me/password", json=data, headers=headers)
    assert response.status_code == 503
    assert "private SMTP response" not in response.get_data(as_text=True)
    assert "private SMTP response" not in caplog.text
    assert client.get("/api/me").status_code == 200
    login(app, email)


def test_signup_rejects_reserved_domains_without_sending_mail(app, verification):
    sent, _ = verification
    client = app.test_client()
    headers = token(client)
    for email in ("demo@example.test", "demo@EXAMPLE.COM", "demo@sub.example.net", "demo@mail.invalid"):
        response = client.post(
            "/api/auth/register", json={"email": email, "password": "DemoPassword123!"}, headers=headers,
        )
        assert response.status_code == 400
        assert "use a real email address" in response.json["error"]["message"]
    assert not sent


def test_existing_dummy_account_can_sign_in_but_cannot_receive_a_code(app, verification):
    sent, _ = verification
    client, headers = login(app)
    assert client.get("/api/me").status_code == 200
    response = client.post(
        "/api/me/password", headers=headers,
        json={"current_password": "DemoParking123!", "new_password": "ChangedPassword!2026"},
    )
    assert response.status_code == 400
    assert "test email and cannot receive codes" in response.json["error"]["message"]
    assert not sent


def test_sender_uses_authenticated_starttls(app, monkeypatch):
    smtp = MagicMock()
    factory = MagicMock()
    factory.return_value.__enter__.return_value = smtp
    monkeypatch.setattr("app.email_verification.smtplib.SMTP", factory)
    app.config.update(
        SMTP_HOST="smtp.example.test", SMTP_PORT=587,
        SMTP_USERNAME="service", SMTP_PASSWORD="test-only", SMTP_FROM="parking@example.test",
    )
    with app.app_context():
        _send("recipient@gmail.com", "registration", "012345")
    factory.assert_called_once_with("smtp.example.test", 587, timeout=5)
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("service", "test-only")
    email = smtp.send_message.call_args.args[0]
    assert str(email["To"]) == "recipient@gmail.com"
    assert "012345" in email.get_content()
