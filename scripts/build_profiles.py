import os
import pathlib

import pandas as pd
import psycopg
from dotenv import load_dotenv

MONTHS_TO_USE = 3

data_directory = pathlib.Path(__file__).parent.parent / "data"
historic_data = list(data_directory.glob("*.csv"))

if not historic_data:
    raise FileNotFoundError("No historic data files found in the data directory.")

# Sort chronologically by filename
historic_data = sorted(historic_data)[-MONTHS_TO_USE:]

df = pd.concat([pd.read_csv(f) for f in historic_data], ignore_index=True)

df["started_at"], df["ended_at"] = pd.to_datetime(df["started_at"]), pd.to_datetime(df["ended_at"])


load_dotenv()

user = os.environ["POSTGRES_USER"]
password = os.environ["POSTGRES_PASSWORD"]
db = os.environ["POSTGRES_DB"]
host = os.environ["POSTGRES_HOST"]

try:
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
            SELECT station_id, short_name FROM stations
            """
        )
        short_name_to_station_id = {row[1]: row[0] for row in cursor.fetchall()}
except Exception as e:
    print(f"Error loading stations: {e}")
    exit(1)

SLOTS_PER_HOUR = 4
MINS_IN_SLOT = 60 // SLOTS_PER_HOUR
SATURDAY = 5


def prepare_trip_events(df, station_column, time_column, short_name_to_station_id_map):
    events = df[[station_column, time_column]].copy()
    events["station_id"] = events[station_column].map(short_name_to_station_id_map)
    events = events.dropna(subset=["station_id"])
    events["timeslot"] = events[time_column].dt.hour * SLOTS_PER_HOUR + events[time_column].dt.minute // MINS_IN_SLOT
    events["day_type"] = events[time_column].dt.day_of_week.apply(lambda x: "weekday" if x < SATURDAY else "weekend")
    events["date"] = events[time_column].dt.date
    return events


departures = prepare_trip_events(df, "start_station_id", "started_at", short_name_to_station_id)
departure_counts = departures.groupby(["station_id", "day_type", "timeslot"]).size().reset_index(name="departure_count")
arrivals = prepare_trip_events(df, "end_station_id", "ended_at", short_name_to_station_id)
arrival_counts = arrivals.groupby(["station_id", "day_type", "timeslot"]).size().reset_index(name="arrival_count")
days_per_type = departures.groupby("day_type")["date"].nunique()

profiles = pd.merge(
    departure_counts,
    arrival_counts,
    on=["station_id", "day_type", "timeslot"],
    how="outer",
)

profiles = profiles.fillna(0)
profiles["num_days"] = profiles["day_type"].map(days_per_type)
profiles["avg_departures"] = profiles["departure_count"] / profiles["num_days"]
profiles["avg_arrivals"] = profiles["arrival_count"] / profiles["num_days"]
columns = ["station_id", "day_type", "timeslot", "avg_departures", "avg_arrivals", "num_days"]
rows = list(profiles[columns].itertuples(index=False, name=None))

try:
    with psycopg.connect(
        host=host,
        port=5432,
        dbname=db,
        user=user,
        password=password,
    ) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM station_flow_by_timeslot")
        with cursor.copy("COPY station_flow_by_timeslot (station_id, day_type, timeslot, avg_departures, avg_arrivals, num_days) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)
    print(f"Successfully saved profiles for {len(rows)} station-time slot combinations.")
except Exception as e:
    print(f"Error saving profiles: {e}")
    exit(1)
