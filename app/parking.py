from flask import current_app, g, jsonify, request, session
from sqlalchemy import select
from .http import api, body, db, fail, now
import json
from datetime import datetime, timezone
from .models import lots, lot_permits, permits, lot_updates, UNREPORTED_AT
from .services import count_is_current, recommend_parking, update_lot


@api.get("/api/map/lots")
def map_lots():
    """Authenticated, read-only availability snapshot shared by both roles."""
    checked_at = now()
    with db().connect() as conn:
        records = []
        for row in conn.execute(select(lots).order_by(lots.c.name, lots.c.lot_id)).mappings():
            accepted = list(conn.execute(
                select(permits.c.name).join(lot_permits)
                .where(lot_permits.c.lot_id == row["lot_id"])
                .order_by(permits.c.permit_id)
            ).scalars())
            records.append({key: row[key] for key in
                            ("lot_id", "name", "capacity", "available_spaces", "status", "updated_at")}
                           | {"accepted_permits": accepted,
                              "has_report": row["updated_at"] != UNREPORTED_AT,
                              "report_stale": not count_is_current(row["updated_at"], checked_at)})
    return jsonify(lots=records, fetched_at=checked_at.astimezone(timezone.utc).isoformat(),
                   refresh_seconds=15, source="Administrator-reported demo availability")


@api.get("/api/recommendations")
def recommendation():
    with db().connect() as conn:
        return jsonify(recommend_parking(conn, g.user["user_id"], now()))


@api.get("/api/admin/lots")
def admin_lots():
    with db().connect() as conn:
        records = []
        for row in conn.execute(select(lots).order_by(lots.c.name, lots.c.lot_id)).mappings():
            row = dict(row)
            row["has_report"] = row["updated_at"] != UNREPORTED_AT
            row["permit_ids"] = list(
                conn.execute(
                    select(lot_permits.c.permit_id).where(
                        lot_permits.c.lot_id == row["lot_id"]
                    )
                ).scalars()
            )
            records.append(row)
        return jsonify(records)


@api.patch("/api/admin/lots/<int:lid>")
def lot_update(lid):
    changes = body()
    with db().begin() as conn:
        result, audit_changes = update_lot(conn, lid, changes, now())
        conn.execute(
            lot_updates.insert().values(
                lot_id=lid,
                actor_id=g.user["user_id"],
                changed_at=datetime.now(timezone.utc).isoformat(),
                changes_json=json.dumps(audit_changes, sort_keys=True),
            )
        )
    return jsonify(result)


@api.put("/api/admin/lots/<int:lid>/permits")
def rules(lid):
    ids = body().get("permit_ids")
    if (
        not isinstance(ids, list)
        or any(type(i) is not int for i in ids)
        or len(ids) != len(set(ids))
    ):
        raise ValueError("Provide a list of unique permit IDs.")
    with db().begin() as conn:
        if (
            conn.execute(select(lots.c.lot_id).where(lots.c.lot_id == lid)).first()
            is None
        ):
            raise LookupError("Lot not found.")
        known = set(conn.execute(select(permits.c.permit_id)).scalars())
        if not set(ids) <= known:
            raise ValueError("Unknown permit ID.")
        conn.execute(lot_permits.delete().where(lot_permits.c.lot_id == lid))
        if ids:
            conn.execute(
                lot_permits.insert(), [dict(lot_id=lid, permit_id=i) for i in ids]
            )
        conn.execute(
            lot_updates.insert().values(
                lot_id=lid,
                actor_id=g.user["user_id"],
                changed_at=datetime.now(timezone.utc).isoformat(),
                changes_json=json.dumps({"permit_ids": ids}, sort_keys=True),
            )
        )
    return jsonify(permit_ids=ids)


@api.get("/api/admin/history")
def history():
    with db().connect() as conn:
        rows = conn.execute(
            select(lot_updates).order_by(lot_updates.c.update_id.desc()).limit(50)
        ).mappings()
        result = []
        for row in rows:
            item = dict(row)
            item["changes"] = json.loads(item.pop("changes_json"))
            result.append(item)
    return jsonify(result)
