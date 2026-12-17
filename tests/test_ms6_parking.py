from datetime import timedelta

from sqlalchemy import select
from alembic import command
from alembic.config import Config
from pathlib import Path

from app.campus_catalog_v1 import DESTINATIONS
from app.models import buildings, classes, lot_permits, lots, walks
from test_project import FIXED, app, login


def test_expired_counts_do_not_rank_and_same_count_can_be_reported_again(app):
    student, _ = login(app)
    admin, headers = login(app, "jordan@example.test")
    with app.extensions["db"].begin() as conn:
        conn.execute(lots.update().values(updated_at=(FIXED - timedelta(days=7)).isoformat()))
    response = student.get("/api/recommendations").json
    assert response["recommendation"] is None
    assert response["reason"] == "outdated_availability"
    assert all(lot["report_stale"] for lot in student.get("/api/map/lots").json["lots"])
    assert admin.patch("/api/admin/lots/2", json={"status": "open"}, headers=headers).status_code == 200
    assert student.get("/api/recommendations").json["recommendation"] is None
    assert admin.patch("/api/admin/lots/2", json={"available_spaces": 18}, headers=headers).status_code == 200
    restored = student.get("/api/recommendations").json["recommendation"]
    assert restored["name"] == "Lot B"
    assert restored["arrival_buffer_minutes"] == 5
    assert restored["parked_by"] == "2026-10-06T09:50:00-04:00"
    assert not student.get("/api/map/lots").json["lots"][1]["report_stale"]


def test_existing_catalog_can_add_destinations_without_resetting_data(app):
    engine = app.extensions["db"]
    with engine.begin() as conn:
        conn.execute(walks.delete().where(walks.c.building_id != 1))
        conn.execute(buildings.delete().where(buildings.c.building_id != 1))
        conn.execute(lots.update().where(lots.c.lot_id == 1).values(available_spaces=4))
    runner = app.test_cli_runner()
    assert runner.invoke(args=["init-catalog"]).exit_code == 0
    assert runner.invoke(args=["init-catalog"]).exit_code == 0
    student, headers = login(app)
    destinations = {item["name"]: item["building_id"] for item in student.get("/api/buildings").json}
    assert set(destinations) == {destination[0] for destination in DESTINATIONS}
    assert destinations["B. Davis Schwartz Library"] == 1
    saved = student.patch("/api/classes/2", json={"building_id": destinations["Hillwood Commons"]}, headers=headers)
    assert saved.status_code == 200
    response = student.get("/api/recommendations").json
    assert response["class_info"]["building_name"] == "Hillwood Commons"
    assert response["recommendation"]["name"] == "Lot A"
    with engine.connect() as conn:
        assert conn.execute(select(lots.c.available_spaces).where(lots.c.lot_id == 1)).scalar_one() == 4
        assert len(conn.execute(select(classes.c.class_id)).all()) == 7


def test_existing_catalog_adds_new_lots_without_resetting_staff_parking(app):
    with app.extensions["db"].begin() as conn:
        conn.execute(walks.delete().where(walks.c.lot_id.in_([5, 6])))
        conn.execute(lot_permits.delete().where(lot_permits.c.lot_id.in_([5, 6])))
        conn.execute(lots.delete().where(lots.c.lot_id.in_([5, 6])))
        conn.execute(lots.update().where(lots.c.lot_id == 4).values(
            name="Staff Lot", available_spaces=3, status="closed",
        ))
    runner = app.test_cli_runner()
    assert runner.invoke(args=["init-catalog"]).exit_code == 0
    assert runner.invoke(args=["init-catalog"]).exit_code == 0
    student, _ = login(app)
    by_id = {item["lot_id"]: item for item in student.get("/api/map/lots").json["lots"]}
    assert len(by_id) == 6
    assert by_id[4]["name"] == "Staff Parking A"
    assert by_id[4]["available_spaces"] == 3 and by_id[4]["status"] == "closed"
    assert by_id[5]["name"] == "Lot D" and by_id[5]["accepted_permits"] == ["Student"]
    assert by_id[6]["name"] == "Staff Parking B" and by_id[6]["accepted_permits"] == ["Staff"]
    assert all(not by_id[lot_id]["has_report"] and by_id[lot_id]["report_stale"] for lot_id in [5, 6])
    with app.extensions["db"].connect() as conn:
        assert len(conn.execute(select(walks).where(walks.c.lot_id.in_([5, 6]))).all()) == 2 * len(DESTINATIONS)


def test_catalog_upgrade_keeps_saved_class_and_report_and_applies_new_capacity(app):
    engine = app.extensions["db"]
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "migrations"))
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        command.stamp(config, "0005_email_codes")
        conn.execute(walks.delete().where(walks.c.building_id > 3))
        conn.execute(buildings.delete().where(buildings.c.building_id > 3))
        conn.execute(buildings.update().where(buildings.c.building_id == 1)
                     .values(name="Library Building"))
        conn.execute(lots.update().where(lots.c.lot_id == 2).values(
            capacity=50, available_spaces=7, updated_at=FIXED.isoformat(),
        ))
        command.upgrade(config, "head")
        assert conn.execute(select(classes.c.building_id).where(classes.c.class_id == 1)).scalar_one() == 1
        assert len(conn.execute(select(walks)).all()) == 6 * len(DESTINATIONS)
    admin, headers = login(app, "jordan@example.test")
    student, _ = login(app)
    order = [1, 2, 3, 5, 4, 6]
    mapped = student.get("/api/map/lots").json["lots"]
    assert [lot["lot_id"] for lot in mapped] == order
    assert [lot["lot_id"] for lot in admin.get("/api/admin/lots").json] == order
    assert all(lot["capacity"] == 100 for lot in mapped)
    assert mapped[1]["available_spaces"] == 7
    assert mapped[1]["updated_at"] == FIXED.isoformat()
    assert admin.patch("/api/admin/lots/2", json={"available_spaces": 100}, headers=headers).status_code == 200
