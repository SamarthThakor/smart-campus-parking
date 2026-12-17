"""LIU Post destinations and simulated lot settings introduced by migration 0006."""

from math import ceil, cos, hypot, radians

import sqlalchemy as sa


# Display names from LIU's Post campus map. Coordinates are approximate centers
# of the matching OpenStreetMap footprints in the app's campus geometry.
DESTINATIONS = (
    ("B. Davis Schwartz Library", 40.819489, -73.598917),
    ("Humanities Hall", 40.818567, -73.597453),
    ("Hillwood Commons", 40.817615, -73.596238),
    ("Arts/Performance Building", 40.818881, -73.598445),
    ("Kumble Hall", 40.819751, -73.597683),
    ("Crafts Center", 40.820259, -73.597520),
    ("Pell Hall (Life Sciences)", 40.820385, -73.596394),
    ("Roth Hall", 40.820710, -73.595508),
    ("Hoxie Hall", 40.820512, -73.594866),
    ("Tilles Center for the Performing Arts", 40.817295, -73.597333),
    ("Abrams Communication Center", 40.817163, -73.596554),
    ("Kahn Discovery Center", 40.817821, -73.598771),
)

LOT_LOCATIONS = {
    1: (40.816396, -73.594931),
    2: (40.819274, -73.599685),
    3: (40.817443, -73.594670),
    4: (40.821474, -73.595143),
    5: (40.816774, -73.596420),
    6: (40.821586, -73.590856),
}


def walking_minutes(start, end):
    latitude, longitude = map(float, start)
    north, east = end
    meters = 111_195 * hypot(north - latitude, (east - longitude) * cos(radians(latitude)))
    # Allow for non-straight paths at 80 meters/minute. These are demo estimates.
    return max(1, ceil(meters * 1.25 / 80))


def apply_campus_catalog(conn):
    """Upgrade catalog rows in place, including preserving referenced building IDs."""
    lots = sa.table("parking_lot", sa.column("lot_id"), sa.column("capacity"),
                    sa.column("latitude"), sa.column("longitude"))
    buildings = sa.table("building", sa.column("building_id"), sa.column("name"),
                         sa.column("latitude"), sa.column("longitude"))
    walks = sa.table("walk_estimate", sa.column("lot_id"), sa.column("building_id"),
                     sa.column("walking_minutes"))
    locations = {row.lot_id: (row.latitude, row.longitude) for row in conn.execute(lots.select())}
    if not locations:
        return
    conn.execute(lots.update().where(lots.c.capacity != 100).values(capacity=100))
    conn.execute(buildings.update().where(buildings.c.name == "Library Building")
                 .values(name=DESTINATIONS[0][0]))
    building_ids = {name: key for name, key in conn.execute(sa.select(buildings.c.name, buildings.c.building_id))}
    existing_walks = {tuple(row) for row in conn.execute(sa.select(walks.c.lot_id, walks.c.building_id))}
    for name, latitude, longitude in DESTINATIONS:
        building_id = building_ids.get(name)
        if building_id is None:
            building_id = conn.execute(
                buildings.insert().values(name=name, latitude=latitude, longitude=longitude)
                .returning(buildings.c.building_id)
            ).scalar_one()
        else:
            conn.execute(buildings.update().where(buildings.c.building_id == building_id)
                         .values(latitude=latitude, longitude=longitude))
        estimates = [
            dict(lot_id=lot_id, building_id=building_id,
                 walking_minutes=walking_minutes(LOT_LOCATIONS.get(lot_id, location), (latitude, longitude)))
            for lot_id, location in locations.items() if (lot_id, building_id) not in existing_walks
        ]
        if estimates:
            conn.execute(walks.insert(), estimates)
