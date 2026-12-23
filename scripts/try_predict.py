from datetime import datetime, timedelta, timezone
import os
import sys

import psycopg
from dotenv import load_dotenv

from headlight.predict import BOSTON_TZ, predict_bike_availability

STATION_NAME = sys.argv[1] if len(sys.argv) > 1 else "Ames St at Main St"
MINUTES_AHEAD = [0, 15, 30, 60, 120, 180]

load_dotenv()

with psycopg.connect(
    host=os.environ["POSTGRES_HOST"],
    port=5432,
    dbname=os.environ["POSTGRES_DB"],
    user=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
) as conn:
    with conn.cursor() as cursor:
        cursor.execute("SELECT station_id, capacity FROM stations WHERE name = %s", (STATION_NAME,))
        station = cursor.fetchone()
        if not station:
            sys.exit(f"No station named {STATION_NAME!r}")
        station_id, capacity = station

        cursor.execute(
            """
            SELECT num_bikes_available, last_reported
            FROM station_snapshots
            WHERE station_id = %s
            ORDER BY last_reported DESC
            LIMIT 1
            """,
            (station_id,),
        )
        snapshot = cursor.fetchone()

    if snapshot:
        bikes_now, last_reported = snapshot
        age = datetime.now(timezone.utc) - last_reported
        print(f"{STATION_NAME}: {bikes_now} bikes now, capacity {capacity}, snapshot {int(age.total_seconds())}s old")
    else:
        print(f"{STATION_NAME}: no snapshots yet")

    now = datetime.now(timezone.utc)
    for minutes in MINUTES_AHEAD:
        target = now + timedelta(minutes=minutes)
        prediction = predict_bike_availability(conn, station_id, target)
        label = target.astimezone(BOSTON_TZ).strftime("%H:%M")
        shown = "None (can't predict)" if prediction is None else f"{prediction:.1f}"
        print(f"  +{minutes:>3} min ({label}): {shown}")
