"""Profile ownership, password revocation, migration and rollback regressions."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash

from app import create_app
from app.models import users, auth_sessions
from test_project import app, login, token

OLD = "DemoParking123!"
NEW = "NewParkingPassword456!"


@pytest.mark.parametrize("email", ["alex@example.test", "jordan@example.test"])
def test_profile_saved_for_owner_only_and_exported(app, email):
    client, headers = login(app, email)
    before = client.get("/api/me").json
    result = client.patch("/api/me", json={"display_name": "  Renée Patel  "}, headers=headers)
    assert result.status_code == 200
    assert result.json == {"display_name": "Renée Patel"}
    current = client.get("/api/me").json
    assert current == dict(before, display_name="Renée Patel")
    assert client.get("/api/me/export").json["account"]["display_name"] == "Renée Patel"
    with app.extensions["db"].connect() as conn:
        assert conn.execute(select(users.c.display_name).where(users.c.email != email)).scalar_one() == ""
    assert client.patch("/api/me", json={"display_name": ""}, headers=headers).status_code == 200


@pytest.mark.parametrize("payload", [
    {}, {"display_name": None}, {"display_name": 42}, {"display_name": "x" * 81},
    {"display_name": "A\nB"}, {"display_name": "Test", "role": "admin"},
    {"display_name": "Test", "user_id": 2}, {"email": "new@example.test"},
])
def test_invalid_profile_cannot_change_account(app, payload):
    client, headers = login(app)
    before = client.get("/api/me").json
    assert client.patch("/api/me", json=payload, headers=headers).status_code == 400
    assert client.get("/api/me").json == before


def test_profile_and_password_require_authentication_and_csrf(app):
    anonymous = app.test_client()
    for path, method, payload in [('/api/me', 'patch', {'display_name': 'Name'}),
                                  ('/api/me/password', 'post', {'current_password': OLD, 'new_password': NEW})]:
        assert getattr(anonymous, method)(path, json=payload, headers=token(anonymous)).status_code == 401
        client, _ = login(app)
        assert getattr(client, method)(path, json=payload).status_code == 403


@pytest.mark.parametrize("email", ["alex@example.test", "jordan@example.test"])
def test_password_change_revokes_all_owner_sessions_and_preserves_other_users(app, email):
    client, headers = login(app, email)
    second, _ = login(app, email)
    other_email = "jordan@example.test" if email == "alex@example.test" else "alex@example.test"
    other, _ = login(app, other_email)
    response = client.post('/api/me/password', json={'current_password': OLD, 'new_password': NEW}, headers=headers)
    assert response.status_code == 200
    assert client.get('/api/me').status_code == second.get('/api/me').status_code == 401
    assert other.get('/api/me').status_code == 200
    assert client.post('/api/auth/login', json={'email': email, 'password': OLD}, headers=token(client)).status_code == 401
    assert client.post('/api/auth/login', json={'email': email, 'password': NEW}, headers=token(client)).status_code == 200
    with app.extensions['db'].connect() as conn:
        saved = conn.execute(select(users.c.password_hash).where(users.c.email == email)).scalar_one()
    assert saved != NEW and check_password_hash(saved, NEW)
    assert 'password_hash' not in client.get('/api/me/export').text


@pytest.mark.parametrize('current,new,status', [('wrong', NEW, 401), (OLD, 'short', 400), (OLD, OLD, 400), (None, NEW, 400), (OLD, 'x' * 129, 400)])
def test_password_validation_preserves_current_login(app, current, new, status):
    client, headers = login(app)
    assert client.post('/api/me/password', json={'current_password': current, 'new_password': new}, headers=headers).status_code == status
    assert client.get('/api/me').status_code == 200
    login(app)


def test_password_unknown_fields_and_attempt_limit(app):
    client, headers = login(app)
    assert client.post('/api/me/password', json={'current_password': OLD, 'new_password': NEW, 'user_id': 2}, headers=headers).status_code == 400
    app.config.update(RATE_LIMIT_ENABLED=True, AUTH_ACCOUNT_LIMIT=1)
    payload = {'current_password': 'wrong', 'new_password': NEW}
    assert client.post('/api/me/password', json=payload, headers=headers).status_code == 401
    response = client.post('/api/me/password', json=payload, headers=headers)
    assert response.status_code == 429 and 'Retry-After' in response.headers


def test_password_failure_rolls_back_hash_and_session_revocations(app):
    client, headers = login(app)
    engine = app.extensions['db']
    def fail_delete(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith('DELETE FROM auth_session'):
            raise OperationalError(statement, parameters, Exception('injected test outage'))
    event.listen(engine, 'before_cursor_execute', fail_delete)
    try:
        result = client.post('/api/me/password', json={'current_password': OLD, 'new_password': NEW}, headers=headers)
        assert result.status_code == 503 and 'injected' not in result.text
    finally:
        event.remove(engine, 'before_cursor_execute', fail_delete)
    assert client.get('/api/me').status_code == 200
    login(app)


def test_beta_migration_preserves_account_and_name_survives_restart(tmp_path):
    url = 'sqlite:///' + (tmp_path / 'beta.db').as_posix()
    engine = create_engine(url)
    cfg = Config()
    cfg.set_main_option('script_location', str(Path(__file__).resolve().parents[1] / 'migrations'))
    with engine.begin() as conn:
        cfg.attributes['connection'] = conn
        command.upgrade(cfg, '0003_alpha_security')
        conn.execute(text("INSERT INTO user (email,password_hash,role) VALUES ('legacy@example.test','unchanged-hash','student')"))
    engine.dispose()
    upgraded = create_app({'TESTING': True, 'DATABASE_URL': url})
    with upgraded.extensions['db'].begin() as conn:
        row = conn.execute(select(users)).mappings().one()
        assert row['email'] == 'legacy@example.test' and row['display_name'] == ''
        assert row['password_hash'] == 'unchanged-hash'
        conn.execute(users.update().values(display_name='Legacy Student'))
    upgraded.extensions['db'].dispose()
    restarted = create_app({'TESTING': True, 'DATABASE_URL': url})
    with restarted.extensions['db'].connect() as conn:
        assert conn.execute(select(users.c.display_name)).scalar_one() == 'Legacy Student'
    restarted.extensions['db'].dispose()


def test_login_cannot_issue_session_using_pre_change_hash(app, monkeypatch):
    from app import auth
    from werkzeug.security import generate_password_hash
    original = auth.check_password_hash
    replacement = generate_password_hash(NEW)
    def concurrent_change(stored_hash, password):
        valid = original(stored_hash, password)
        with app.extensions['db'].begin() as conn:
            conn.execute(users.update().where(users.c.user_id == 1).values(password_hash=replacement))
        return valid
    monkeypatch.setattr(auth, 'check_password_hash', concurrent_change)
    client = app.test_client()
    response = client.post('/api/auth/login', json={'email': 'alex@example.test', 'password': OLD}, headers=token(client))
    assert response.status_code == 401
    assert client.get('/api/me').status_code == 401
    with app.extensions['db'].connect() as conn:
        assert conn.execute(select(auth_sessions)).all() == []
