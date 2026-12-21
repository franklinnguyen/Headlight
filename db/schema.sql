CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE stations (
    station_id  TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    short_name  TEXT NOT NULL UNIQUE,
    geom   GEOGRAPHY(POINT, 4326) NOT NULL,
    capacity    INT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX stations_geom_idx ON stations USING GIST (geom);

CREATE TABLE station_snapshots (
    station_id       TEXT NOT NULL REFERENCES stations,
    last_reported     TIMESTAMPTZ NOT NULL,
    num_bikes_available  INT NOT NULL,
    num_ebikes_available INT,
    num_docks_available  INT NOT NULL,
    is_renting       BOOLEAN NOT NULL,
    is_returning     BOOLEAN NOT NULL,
    PRIMARY KEY (station_id, last_reported)
);

CREATE TABLE station_flow_by_timeslot (
    station_id      TEXT NOT NULL REFERENCES stations,
    day_type        TEXT NOT NULL CHECK (day_type IN ('weekday', 'weekend')),
    timeslot            SMALLINT NOT NULL CHECK (timeslot BETWEEN 0 AND 95),  -- 15-min slots, local time
    avg_departures  REAL NOT NULL,
    avg_arrivals    REAL NOT NULL,
    num_days          INT NOT NULL,
    PRIMARY KEY (station_id, day_type, timeslot)
);