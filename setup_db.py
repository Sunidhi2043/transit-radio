import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("DATABASE_URL is missing. Add it to your .env file.")

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS snapshots (
    id               BIGSERIAL PRIMARY KEY,
    taken_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    active_trips     INTEGER,
    trips_with_delay INTEGER,
    avg_delay        REAL,
    p90_delay        INTEGER,
    pct_late         REAL,
    temperature_c    REAL,
    precipitation_mm REAL
);
"""

with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE)

        # round-trip test: write one row, read it back, then remove it
        cur.execute(
            "INSERT INTO snapshots (active_trips, avg_delay, pct_late) "
            "VALUES (1, 1.0, 1.0) RETURNING id"
        )
        test_id = cur.fetchone()[0]
        cur.execute("SELECT id, taken_at, active_trips FROM snapshots WHERE id = %s", (test_id,))
        print("test row read back:", cur.fetchone())
        cur.execute("DELETE FROM snapshots WHERE id = %s", (test_id,))

        cur.execute("SELECT count(*) FROM snapshots")
        print("rows in table now:", cur.fetchone()[0])

print("database is ready")