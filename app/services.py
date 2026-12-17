from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from .models import users, classes, lots, lot_permits, walks, buildings, permits

MAX_REPORT_AGE = timedelta(hours=24)
ARRIVAL_BUFFER_MINUTES = 5


def count_is_current(updated_at, checked_at):
    """Treat invalid, future and expired report times as unknown availability."""
    try:
        reported_at = datetime.fromisoformat(updated_at)
    except (TypeError, ValueError):
        return False
    return reported_at.tzinfo is not None and timedelta(0) <= checked_at - reported_at < MAX_REPORT_AGE


def get_next_class(conn, user_id, now):
    if now.tzinfo is None:
        raise ValueError("now must include a time zone")
    rows = conn.execute(
        select(classes, buildings.c.name.label("building_name"))
        .join(buildings, classes.c.building_id == buildings.c.building_id)
        .where(classes.c.user_id == user_id)
    ).mappings()
    upcoming = []
    for row in rows:
        item = dict(row)
        day = now.date() + timedelta(days=(item["weekday"] - now.weekday()) % 7)
        occurrence = datetime.combine(day, item["start_time"], tzinfo=now.tzinfo)
        if occurrence < now:
            occurrence += timedelta(days=7)
        item["starts_at"] = occurrence.isoformat()
        upcoming.append(item)
    return (
        min(upcoming, key=lambda c: (c["starts_at"], c["class_id"]))
        if upcoming
        else None
    )


def recommend_parking(conn, user_id, now):
    next_class = get_next_class(conn, user_id, now)
    result = dict(
        class_info=next_class,
        recommendation=None,
        alternatives=[],
        reason=None,
        campus_timezone=str(now.tzinfo),
        provisional=bool(
            next_class
            and datetime.fromisoformat(next_class["starts_at"]).date() != now.date()
        ),
    )
    if next_class is None:
        result["reason"] = "no_upcoming_class"
        return result
    permit_id = conn.execute(
        select(users.c.permit_id).where(users.c.user_id == user_id)
    ).scalar()
    if permit_id is None:
        result["reason"] = "permit_required"
        return result
    query = (
        select(lots, walks.c.walking_minutes)
        .join(lot_permits, lots.c.lot_id == lot_permits.c.lot_id)
        .join(walks, lots.c.lot_id == walks.c.lot_id)
        .where(
            lot_permits.c.permit_id == permit_id,
            walks.c.building_id == next_class["building_id"],
            lots.c.status == "open",
        )
        .order_by(
            walks.c.walking_minutes, lots.c.available_spaces.desc(), lots.c.lot_id
        )
    )
    candidates = []
    has_outdated_report = False
    for record in conn.execute(query).mappings():
        lot = dict(record)
        if not count_is_current(lot["updated_at"], now):
            has_outdated_report = True
            continue
        if lot["available_spaces"] == 0:
            continue
        lot["accepted_permits"] = list(
            conn.execute(
                select(permits.c.name)
                .join(lot_permits, permits.c.permit_id == lot_permits.c.permit_id)
                .where(lot_permits.c.lot_id == lot["lot_id"])
                .order_by(permits.c.name)
            ).scalars()
        )
        parked_by = datetime.fromisoformat(next_class["starts_at"]) - timedelta(
            minutes=lot["walking_minutes"] + ARRIVAL_BUFFER_MINUTES
        )
        lot.update(
            permit_eligible=True,
            arrival_buffer_minutes=ARRIVAL_BUFFER_MINUTES,
            parked_by=parked_by.isoformat(),
            late_arrival_warning=now > parked_by,
        )
        candidates.append(lot)
    if candidates:
        result.update(recommendation=candidates[0], alternatives=candidates[1:3])
    else:
        result["reason"] = "outdated_availability" if has_outdated_report else "no_eligible_lot"
    return result


def update_lot(conn, lot_id, changes, reported_at):
    current = (
        conn.execute(select(lots).where(lots.c.lot_id == lot_id)).mappings().first()
    )
    if current is None:
        raise LookupError("Lot not found.")
    if not changes or set(changes) - {"available_spaces", "status"}:
        raise ValueError("Provide available_spaces and/or status.")
    spaces = changes.get("available_spaces", current["available_spaces"])
    status = changes.get("status", current["status"])
    if type(spaces) is not int or not 0 <= spaces <= current["capacity"]:
        raise ValueError("Available spaces must be between zero and capacity.")
    if status not in {"open", "closed"}:
        raise ValueError("Status must be open or closed.")
    if spaces == 0 or status == "closed":
        spaces = 0
        status = "closed"
    values = dict(available_spaces=spaces, status=status)
    audit_changes = {
        key: value for key, value in values.items()
        if key in changes or value != current[key]
    }
    if "available_spaces" in audit_changes:
        values["updated_at"] = reported_at.astimezone(timezone.utc).isoformat()
    conn.execute(lots.update().where(lots.c.lot_id == lot_id).values(**values))
    result = dict(
        conn.execute(select(lots).where(lots.c.lot_id == lot_id)).mappings().one()
    )
    return result, audit_changes
