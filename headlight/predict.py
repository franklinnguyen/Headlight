from datetime import datetime, timedelta, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo

import psycopg

MAX_SNAPSHOT_AGE = timedelta(minutes=5)
SLOTS_PER_HOUR = 4
MINS_IN_SLOT = 60 // SLOTS_PER_HOUR
SATURDAY = 5
BOSTON_TZ = ZoneInfo("America/New_York")


def project_availability(
    current_count: int,
    max_count: int,
    net_flows: list[float]
) -> float:
    """
    Projects a count (bikes or open docks) forward by adding the expected change
    for each slot, then clamping the result to between 0 and max_count.

    Args:
        current_count (int): The count right now.
        max_count (int): The most the count can reach (the station's working spots).
        net_flows (list[float]): The expected change in the count for each slot
            (positive adds, negative removes).

    Returns:
        float: The projected count, between 0 and max_count.
    """
    projected = current_count + sum(net_flows)
    # Clamp once, after summing, so the count stays between 0 and max_count
    return max(0.0, min(projected, float(max_count)))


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


class _PredictionInputs(NamedTuple):
    bikes: int
    docks: int
    bike_flows: list[float]


def _load_prediction_inputs(
    conn: psycopg.Connection, station_id: str, target_time: datetime
) -> _PredictionInputs | None:
    """
    Loads what both predictions need: the latest snapshot's bike and dock counts,
    and the expected change in bikes for each slot between the snapshot and
    target_time (arrivals minus departures, scaled by the slot's fraction).

    Returns None if the station has no snapshot, the latest snapshot is older than
    MAX_SNAPSHOT_AGE, or target_time is before the snapshot.
    """
    if target_time.tzinfo is None:
        raise ValueError("target_time must be timezone-aware")

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT num_bikes_available, num_docks_available, last_reported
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

        num_bikes_available, num_docks_available, last_reported = snapshot
        if datetime.now(timezone.utc) - last_reported > MAX_SNAPSHOT_AGE:
            return None
        if target_time < last_reported:
            return None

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
    bike_flows = [
        net_flow_by_slot.get((day_type, timeslot), 0.0) * fraction
        for day_type, timeslot, fraction in slots
    ]
    return _PredictionInputs(num_bikes_available, num_docks_available, bike_flows)


def predict_bike_availability(conn: psycopg.Connection, station_id: str, target_time: datetime) -> float | None:
    """
    Predicts how many bikes a station will have at target_time, starting from its
    latest snapshot and applying the historical net flow of each slot in between.

    The ceiling is the number of working spots in the snapshot (bikes + docks), not
    the listed capacity, because broken bikes and docks take up spots that can't be
    used.

    Args:
        conn (psycopg.Connection): An open database connection.
        station_id (str): The station's GBFS station_id.
        target_time (datetime): When to predict for. Must be timezone-aware.

    Returns:
        float | None: The predicted number of bikes, or None if the station has no
        snapshot, the latest snapshot is older than MAX_SNAPSHOT_AGE, or target_time
        is before the snapshot.
    """
    inputs = _load_prediction_inputs(conn, station_id, target_time)
    if inputs is None:
        return None
    working_spots = inputs.bikes + inputs.docks
    return project_availability(inputs.bikes, working_spots, inputs.bike_flows)


def predict_dock_availability(conn: psycopg.Connection, station_id: str, target_time: datetime) -> float | None:
    """
    Predicts how many open docks a station will have at target_time. Docks move
    opposite to bikes: each departure frees a dock, each arrival fills one.

    Args and the None cases are the same as predict_bike_availability.
    """
    inputs = _load_prediction_inputs(conn, station_id, target_time)
    if inputs is None:
        return None
    working_spots = inputs.bikes + inputs.docks
    dock_flows = [-flow for flow in inputs.bike_flows]
    return project_availability(inputs.docks, working_spots, dock_flows)
