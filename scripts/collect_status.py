from datetime import datetime
import os
import time

import httpx
import psycopg
from dotenv import load_dotenv

STATION_STATUS_URL = "https://gbfs.bluebikes.com/gbfs/en/station_status.json"
POLL_INTERVAL_SECONDS = 60

load_dotenv()

user = os.environ["POSTGRES_USER"]
password = os.environ["POSTGRES_PASSWORD"]
db = os.environ["POSTGRES_DB"]
host = os.environ["POSTGRES_HOST"]

while True:
    try:
        response = httpx.get(STATION_STATUS_URL, timeout=10.0)
        response.raise_for_status()

        raw_data = response.json()
        stations = raw_data["data"]["stations"]

        with psycopg.connect(
            host=host,
            port=5432,
            dbname=db,
            user=user,
            password=password,
        ) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT station_id FROM stations
                """
            )
            known_station_ids = {row[0] for row in cursor.fetchall()}
            inserted = 0
            skipped_uninstalled = 0
            skipped_unknown = 0
            for station in stations:
                if not station["is_installed"]:
                    skipped_uninstalled += 1
                    continue
                if station["station_id"] not in known_station_ids:
                    skipped_unknown += 1
                    continue
                cursor.execute(
                    """
                    INSERT INTO station_snapshots (station_id, last_reported, num_bikes_available, num_ebikes_available, num_docks_available, is_renting, is_returning)
                    VALUES (%s, to_timestamp(%s), %s, %s, %s, %s, %s)
                    ON CONFLICT (station_id, last_reported) DO NOTHING
                    """,
                    (
                        station["station_id"],
                        station["last_reported"],
                        station["num_bikes_available"],
                        station.get("num_ebikes_available"),
                        station["num_docks_available"],
                        bool(station["is_renting"]),
                        bool(station["is_returning"]),
                    )
                )
                inserted += cursor.rowcount
        print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} Inserted {inserted} station snapshots, skipped {skipped_uninstalled} uninstalled stations, skipped {skipped_unknown} unknown stations.")
    except Exception as e:
        print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} Error collecting station status: {e}")
    time.sleep(POLL_INTERVAL_SECONDS)
