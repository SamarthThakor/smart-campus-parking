from datetime import datetime, time, timezone
from sqlalchemy import select
from werkzeug.security import generate_password_hash
from .campus_catalog_v1 import apply_campus_catalog
from .models import permits, users, buildings, classes, lots, lot_permits, walks, UNREPORTED_AT


def add_campus_destinations(conn):
    """Extend the course catalog without changing existing classes or lot counts."""
    destinations = [
        ("Humanities Hall", 40.818567, -73.597453, (8, 7, 7, 6, 6, 12)),
        ("Hillwood Commons", 40.817615, -73.596238, (4, 8, 2, 10, 3, 12)),
    ]
    lot_ids = set(conn.execute(select(lots.c.lot_id)).scalars())
    for name, latitude, longitude, estimates in destinations:
        building_id = conn.execute(
            select(buildings.c.building_id).where(buildings.c.name == name)
        ).scalar()
        if building_id is None:
            result = conn.execute(buildings.insert().values(
                name=name, latitude=latitude, longitude=longitude,
            ))
            building_id = result.inserted_primary_key[0]
        existing = set(conn.execute(
            select(walks.c.lot_id).where(walks.c.building_id == building_id)
        ).scalars())
        for lot_id, minutes in enumerate(estimates, start=1):
            if lot_id in lot_ids and lot_id not in existing:
                conn.execute(walks.insert().values(
                    lot_id=lot_id, building_id=building_id, walking_minutes=minutes,
                ))


def extend_parking_catalog(conn):
    """Add demonstration lots without resetting previously reported availability."""
    conn.execute(lots.update().where(
        lots.c.lot_id == 4, lots.c.name == "Staff Lot",
    ).values(name="Staff Parking A"))
    additional_lots = [
        (5, "Lot D", 40, 40.816774, -73.596420, 1, 9),
        (6, "Staff Parking B", 25, 40.821586, -73.590856, 2, 12),
    ]
    for lot_id, name, capacity, latitude, longitude, permit_id, library_minutes in additional_lots:
        existing = conn.execute(select(lots.c.name).where(lots.c.lot_id == lot_id)).scalar()
        if existing is not None:
            if existing != name:
                raise ValueError(f"Parking catalog ID {lot_id} is already in use.")
            continue
        conn.execute(lots.insert().values(
            lot_id=lot_id, name=name, capacity=capacity, available_spaces=0,
            status="open", latitude=latitude, longitude=longitude,
            updated_at=UNREPORTED_AT,
        ))
        conn.execute(lot_permits.insert().values(lot_id=lot_id, permit_id=permit_id))
        conn.execute(walks.insert().values(
            lot_id=lot_id, building_id=1, walking_minutes=library_minutes,
        ))


def seed_catalog(conn):
    """Initialize the demo catalog and add missing destinations or lots."""
    if conn.execute(select(permits.c.permit_id).limit(1)).first():
        extend_parking_catalog(conn)
        add_campus_destinations(conn)
        apply_campus_catalog(conn)
        return
    conn.execute(
        permits.insert(),
        [dict(permit_id=1, name="Student"), dict(permit_id=2, name="Staff")],
    )
    conn.execute(
        buildings.insert(),
        dict(building_id=1, name="Library Building", latitude=40.0, longitude=-74.0),
    )
    updated = datetime.now(timezone.utc).isoformat()
    conn.execute(
        lots.insert(),
        [
            dict(
                lot_id=i,
                name=n,
                capacity=c,
                available_spaces=a,
                status=s,
                latitude=40 + i / 1000,
                longitude=-74 - i / 1000,
                updated_at=updated,
            )
            for i, n, c, a, s in [
                (1, "Lot A", 60, 10, "open"),
                (2, "Lot B", 50, 18, "open"),
                (3, "Lot C", 40, 20, "closed"),
                (4, "Staff Parking A", 20, 10, "open"),
            ]
        ],
    )
    conn.execute(
        lot_permits.insert(),
        [dict(lot_id=i, permit_id=1 if i < 4 else 2) for i in range(1, 5)],
    )
    conn.execute(
        walks.insert(),
        [
            dict(lot_id=i, building_id=1, walking_minutes=v)
            for i, v in [(1, 8), (2, 5), (3, 2), (4, 1)]
        ],
    )
    extend_parking_catalog(conn)
    add_campus_destinations(conn)
    apply_campus_catalog(conn)


def seed_demo(conn):
    if conn.execute(select(users.c.user_id).limit(1)).first():
        raise ValueError(
            "Seed requires an empty user table; existing data was not changed."
        )
    seed_catalog(conn)
    pw = generate_password_hash("DemoParking123!")
    conn.execute(
        users.insert(),
        [
            dict(
                user_id=1,
                email="alex@example.test",
                password_hash=pw,
                role="student",
                permit_id=1,
            ),
            dict(
                user_id=2,
                email="jordan@example.test",
                password_hash=pw,
                role="admin",
                permit_id=None,
            ),
        ],
    )
    conn.execute(
        classes.insert(),
        [
            dict(
                class_id=i + 1,
                user_id=1,
                building_id=1,
                title="Software Engineering (demo)",
                weekday=i,
                start_time=time(10),
                end_time=time(11),
            )
            for i in range(7)
        ],
    )
