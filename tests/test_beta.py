"""Failure injection verifies recovery and private error reporting."""
import io
import re
from sqlalchemy.exc import OperationalError
from test_project import app, login


def test_database_outage_is_recoverable(app, monkeypatch, caplog):
    client, _ = login(app)
    engine = app.extensions["db"]
    def unavailable(*args, **kwargs):
        raise OperationalError("private SQL", {}, Exception("private password"))
    with monkeypatch.context() as patch:
        patch.setattr(engine, "connect", unavailable)
        for path in ("/api/health", "/api/classes"):
            response = client.get(path)
            assert response.status_code == 503
            assert "temporarily unavailable" in response.json["error"]["message"]
            assert response.headers["X-Request-ID"] in caplog.text
    assert "private SQL" not in caplog.text
    assert "private password" not in caplog.text
    assert client.get("/api/classes").status_code == 200


def test_unexpected_exception_is_safe_json(app, caplog):
    @app.get("/api/test-failure")
    def crash():
        raise RuntimeError("secret@example.test password=private")
    response = app.test_client().get("/api/test-failure")
    assert response.status_code == 500
    ref = response.headers["X-Request-ID"]
    assert re.fullmatch("[0-9a-f]{16}", ref)
    assert ref in response.json["error"]["message"] and ref in caplog.text
    assert "RuntimeError" in caplog.text
    assert "secret@example.test" not in response.text + caplog.text
    assert "password=private" not in response.text + caplog.text


def test_unsupported_upload_does_not_change_schedule(app):
    client, headers = login(app)
    before = client.get("/api/classes").json
    response = client.post("/api/classes", headers=headers,
                           data={"file": (io.BytesIO(b"not a schedule"), "bad.csv")})
    assert response.status_code == 400
    assert response.json["error"]["message"] == "A JSON object is required."
    assert client.get("/api/classes").json == before


def test_request_references_are_unique_and_not_client_controlled(app):
    client = app.test_client()
    first = client.get("/api/health", headers={"X-Request-ID": "untrusted"})
    second = client.get("/api/health")
    assert first.headers["X-Request-ID"] != "untrusted"
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


def test_unknown_route_keeps_http_status(app):
    response = app.test_client().get("/api/no-such-route")
    assert response.status_code == 404
    assert response.json["error"]["code"] == 404


def test_map_requires_login_and_has_no_personal_data(app):
    assert app.test_client().get("/api/map/lots").status_code == 401
    client, _ = login(app)
    response = client.get("/api/map/lots")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json["refresh_seconds"] == 15
    assert len(response.json["lots"]) == 6
    assert "email" not in response.text and "password" not in response.text
    assert "Administrator-reported" in response.json["source"]


def test_map_reflects_admin_update_and_student_cannot_write(app):
    student, sh = login(app)
    admin, ah = login(app, "jordan@example.test")
    before = student.get("/api/map/lots").json["lots"][0]
    assert student.patch("/api/admin/lots/1", json={"available_spaces": 3}, headers=sh).status_code == 403
    assert admin.patch("/api/admin/lots/1", json={"available_spaces": 0, "status": "open"}, headers=ah).status_code == 200
    after = student.get("/api/map/lots").json["lots"][0]
    assert after["available_spaces"] == 0 and after["status"] == "closed"
    assert after["updated_at"] != before["updated_at"]
    reopened = admin.patch("/api/admin/lots/1", json={"available_spaces": 3, "status": "open"}, headers=ah)
    assert reopened.json["available_spaces"] == 3 and reopened.json["status"] == "open"


def test_map_geometry_is_local_and_documents_real_source(app):
    response = app.test_client().get("/static/campus-map.json")
    data = response.json
    assert data["source"] == "OpenStreetMap contributors"
    assert data["license"] == "ODbL 1.0"
    assert len(data["lots"]) == 6
    assert len(data["features"]) > 100
    for lot in data["lots"].values():
        assert 40.8145 < lot["latitude"] < 40.824
        assert -73.6015 < lot["longitude"] < -73.5875
