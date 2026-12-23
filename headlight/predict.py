from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import psycopg

MAX_SNAPSHOT_AGE = timedelta(minutes=5)
SLOTS_PER_HOUR = 4
MINS_IN_SLOT = 60 // SLOTS_PER_HOUR
SATURDAY = 5
BOSTON_TZ = ZoneInfo("America/New_York")


def project_bike_count(
    current_bikes: int,
    capacity: int,
    net_flows: list[float]
) -> float:
    """
    Projects the number of bikes at a station after a certain time period based on current bikes, capacity, and net flow.

    Args:
        current_bikes (int): The current number of bikes at the station.
        capacity (int): The maximum capacity of the station.
        net_flows (list[float]): A list of net flows of bikes (positive for incoming, negative for outgoing).

    Returns:
        float: The projected number of bikes at the station after applying the net flow, constrained by capacity.
    """
    projected_bikes = current_bikes + sum(net_flows)
    # Ensure the projected number of bikes does not exceed capacity or drop below zero
    projected_bikes = max(0.0, min(projected_bikes, float(capacity)))
    return float(projected_bikes)


def get_slots_between(start_time: datetime, end_time: datetime) -> list[tuple[str, int, float]]:
    """
    Returns (day_type, timeslot, fraction) for every 15-minute slot that overlaps
    the period from start_time to end_time. fraction is the share of the slot
    inside that period: 1.0 for a full slot, less for the partial slots at either
    end. Slots are labeled in Boston local time, so day_type changes correctly at
    midnight.
    """
    if end_time <= start_time:
        return []

    # Step in UTC so daylight-saving changes don't skip or repeat a slot.
    # Boston's UTC offset is a whole number of hours, so a 15-minute boundary
    # in UTC is also a 15-minute boundary in Boston.
    current = start_time.astimezone(timezone.utc)
    current = current.replace(
        minute=current.minute // MINS_IN_SLOT * MINS_IN_SLOT, second=0, microsecond=0
    )

    slot_length = timedelta(minutes=MINS_IN_SLOT)
    slots = []
    while current < end_time:
        boston_time = current.astimezone(BOSTON_TZ)
        timeslot = boston_time.hour * SLOTS_PER_HOUR + boston_time.minute // MINS_IN_SLOT
        day_type = "weekday" if boston_time.weekday() < SATURDAY else "weekend"
        overlap = min(current + slot_length, end_time) - max(current, start_time)
        slots.append((day_type, timeslot, overlap / slot_length))
        current += slot_length
    return slots


def predict_bike_availability(conn: psycopg.Connection, station_id: str, target_time: datetime) -> float | None:
    """
    Predicts how many bikes a station will have at target_time, starting from its
    latest snapshot and applying the historical net flow of each slot in between.

    Args:
        conn (psycopg.Connection): An open database connection.
        station_id (str): The station's GBFS station_id.
        target_time (datetime): When to predict for. Must be timezone-aware.

    Returns:
        float | None: The predicted number of bikes, or None if the station has no
        snapshot, the latest snapshot is older than MAX_SNAPSHOT_AGE, target_time is
        before the snapshot, or the station isn't in the stations table.
    """
    if target_time.tzinfo is None:
        raise ValueError("target_time must be timezone-aware")

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT num_bikes_available, last_reported
            FROM station_snapshots
            WHERE station_id = %s
            ORDER BY last_reported DESC
            LIMIT 1
            """,
            (station_id,)
        )
        snapshot = cursor.fetchone()
        if not snapshot:
            return None

        num_bikes_available, last_reported = snapshot
        if datetime.now(timezone.utc) - last_reported > MAX_SNAPSHOT_AGE:
            return None
        if target_time < last_reported:
            return None

        cursor.execute(
            """
            SELECT capacity
            FROM stations
            WHERE station_id = %s
            """,
            (station_id,)
        )
        station = cursor.fetchone()
        if not station:
            return None

        capacity = station[0]

        cursor.execute(
            """
            SELECT day_type, timeslot, avg_arrivals - avg_departures
            FROM station_flow_by_timeslot
            WHERE station_id = %s
            """,
            (station_id,)
        )
        profile_rows = cursor.fetchall()

    net_flow_by_slot = {(day_type, timeslot): net_flow for day_type, timeslot, net_flow in profile_rows}
    slots = get_slots_between(last_reported, target_time)
    net_flows = [
        net_flow_by_slot.get((day_type, timeslot), 0.0) * fraction
        for day_type, timeslot, fraction in slots
    ]
    return project_bike_count(num_bikes_available, capacity, net_flows)
