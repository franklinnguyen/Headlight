import os

import httpx
import psycopg
from dotenv import load_dotenv

STATION_INFO_URL = "https://gbfs.bluebikes.com/gbfs/en/station_information.json"
response = httpx.get(STATION_INFO_URL, timeout=10.0)
response.raise_for_status()

raw_data = response.json()
stations = raw_data["data"]["stations"]

load_dotenv()

user = os.environ["POSTGRES_USER"]
password = os.environ["POSTGRES_PASSWORD"]
db = os.environ["POSTGRES_DB"]
host = os.environ["POSTGRES_HOST"]

station_ids = []

try:
    with psycopg.connect(
        host=host,
        port=5432,
        dbname=db,
        user=user,
        password=password,
    ) as conn:
        cursor = conn.cursor()
        for station in stations:
            station_ids.append(station["station_id"])
            cursor.execute(
                """
                INSERT INTO stations (station_id, name, short_name,geom, capacity)
                VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)
                ON CONFLICT (station_id) DO UPDATE SET
                    name = EXCLUDED.name,
                    short_name = EXCLUDED.short_name,
                    geom = EXCLUDED.geom,
                    capacity = EXCLUDED.capacity,
                    is_active = TRUE,
                    updated_at = NOW()
                """,
                (station["station_id"], station["name"], station["short_name"], station["lon"], station["lat"], station["capacity"])
            )
        cursor.execute(
            """
            UPDATE stations
            SET is_active = FALSE
            WHERE station_id <> ALL(%s)
            """
        , (station_ids,))
        deactivated = cursor.rowcount
        cursor.execute(
            """
            SELECT COUNT(*) FROM stations
            """
        )
        count = cursor.fetchone()[0]
        print(f"Total stations loaded: {count}")
        print(f"Stations deactivated: {deactivated}")
except Exception as e:
    print(f"Error loading stations: {e}")
    exit(1)